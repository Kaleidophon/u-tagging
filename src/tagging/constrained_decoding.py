"""
Constrained decoding for tagging a fixed response with <certain>/<uncertain> tags.

ConstrainedAnnotationLogitsProcessor restricts a local model's generation to the text
of a given response plus well-formed tags, so a model asked to tag a response can only
insert tags and never reword it. Used by the finetuning script and by the
HuggingFace client whenever it is asked to tag a given response.

build_grammar() states the same constraint as an EBNF grammar, for engines that
constrain their decoding with one instead of a logits processor: xgrammar, and vLLM
through it. With vLLM (>= 0.12, ``structured_outputs`` API) the grammar is passed as

    # server: vllm serve <model> --structured-outputs-config.backend xgrammar
    client.chat.completions.create(..., extra_body={
        "structured_outputs": {"grammar": build_grammar(text=..., tags=[...])}})
    # offline:
    from vllm.sampling_params import SamplingParams, StructuredOutputsParams
    SamplingParams(structured_outputs=StructuredOutputsParams(
        grammar=build_grammar(text=..., tags=[...])))
"""

# STD
from collections import defaultdict
from dataclasses import dataclass
import re
from typing import Dict, List

# EXT
import torch
from transformers import AutoTokenizer, LogitsProcessor


@dataclass
class _AnnotationState:
    """How far an annotation has come, read back from its decoded text."""

    answer_pos: int = 0  # answer characters reproduced so far
    open_tag: str | None = None  # tag still waiting for its closing counterpart
    chars_in_tag: int = 0  # answer characters emitted since `open_tag` opened
    partial_tag: str = ""  # tag half spelled out at the very end, e.g. "<unc"


class ConstrainedAnnotationLogitsProcessor(LogitsProcessor):
    """Restrict generation to the original answer text plus <certain>/<uncertain> tags.

    The constraint is evaluated on decoded text rather than on fixed token id sequences:
    each step the generation so far is decoded and read back into an `_AnnotationState`,
    then every token whose *text* continues the remaining answer — or a legal tag — is
    allowed. Any tokenisation of a tag is therefore accepted, ``"<c" + "ertain" + ">"``
    as well as ``"<" + "c" + "ertain" + ">"``. That matters because a tag tokenises
    differently in isolation than mid-sentence, so pinning one id sequence per tag makes
    the other spelling — and in practice one of the two tags — unreachable.

    Tag rules: at most one tag is open at a time and is closed by its counterpart; spans
    cover whole words, never cutting into one; spans are never empty; and generation
    cannot stop while a tag is open or the answer is unfinished.

    Requires a tokenizer whose text is the concatenation of its token texts, as
    byte-level BPE (Qwen, Olmo) gives; anything else is rejected in `__init__`. An answer
    that such a tokenizer only spells with byte fragments (emoji, some symbols) cannot be
    reproduced token by token, so those rows are left unconstrained rather than being
    driven into a dead end.
    """

    # opening -> matching closing
    TAG_PAIRS = {"<certain>": "</certain>", "<uncertain>": "</uncertain>"}
    OPENING_TAGS = tuple(TAG_PAIRS.keys())
    # Characters that count as part of a word — a tag boundary may not fall between two
    # of them. Apostrophes and hyphens are included to keep "don't"/"well-known" whole.
    WORD_CHAR = re.compile(r"[\w'’-]")
    # Vocabulary index per tokenizer, filled by `_vocab_text_map` below
    VOCAB_TEXT_MAPS: Dict[str, tuple] = {}

    def __init__(
        self,
        answers: List[str],
        tokenizer: AutoTokenizer,
        eos_token_id: int,
        prompt_length: int,
    ):
        """
        Args:
            answers: Original answer text, one per sequence in the batch.
            tokenizer: Tokenizer used for generation.
            eos_token_id: Token ID that ends a generation.
            prompt_length: Length of the (padded) prompt — generated text starts here.
        """
        self.answers = list(answers)
        self.tokenizer = tokenizer
        self.eos_token_id = eos_token_id
        self.prompt_length = prompt_length
        self.token_texts, self.max_token_len = self._vocab_text_map(tokenizer)

        # Text is tracked as the plain concatenation of its token texts, which holds for
        # byte-level BPE (Qwen, Olmo). SentencePiece-style tokenizers re-insert word
        # spaces only when decoding a whole sequence, so a token would contribute more
        # text than it was matched on and tracking would silently drift out of step.
        probe = "The book <certain>river</certain>, and don't stop."
        probe_tokens = tokenizer.convert_ids_to_tokens(
            tokenizer.encode(probe, add_special_tokens=False)
        )
        if (
            "".join(tokenizer.convert_tokens_to_string([t]) for t in probe_tokens)
            != probe
        ):
            raise ValueError(
                f"{tokenizer.name_or_path} does not spell text as the concatenation of "
                f"its token texts (SentencePiece-style tokenizers do not), which this "
                f"processor relies on."
            )

        # Each position of an answer needs some whole token continuing it: text the
        # tokenizer only spells in byte fragments (emoji, some symbols) would run a
        # constrained decode into a dead end part way through.
        self.constrained = [
            all(self._tokens_starting(answer[index:]) for index in range(len(answer)))
            for answer in self.answers
        ]

        self.any_constrained = any(self.constrained)

        unspellable = self.constrained.count(False)
        if unspellable:
            print(
                f"Warning: {unspellable}/{len(self.answers)} answers contain characters "
                f"the tokenizer only spells in fragments — generating those unconstrained."
            )

    def __call__(self, input_ids: torch.Tensor, scores: torch.Tensor) -> torch.Tensor:
        if input_ids.shape[0] != len(self.answers):
            raise ValueError(
                f"Expected one answer per sequence, got {len(self.answers)} answers "
                f"for {input_ids.shape[0]} sequences."
            )

        if not self.any_constrained:
            return scores

        # One [vocab] buffer reused across rows and refilled per row. Allocating it per
        # row instead runs batch x max_new_tokens times per generate() call, and that
        # stream of identical mid-size transients fragments the caching allocator.
        mask = torch.empty_like(scores[0])

        for row, answer in enumerate(self.answers):
            if not self.constrained[row]:
                continue

            generated = self.tokenizer.decode(
                input_ids[row, self.prompt_length :],
                skip_special_tokens=True,
                # Space cleanup would rewrite the text ("x ," -> "x,") and desync tracking
                clean_up_tokenization_spaces=False,
            )
            allowed = self._allowed_ids(
                answer=answer,
                state=self._read_state(generated=generated, answer=answer),
            )

            # Vocabulary ids can outrun the score width when the tokenizer carries
            # tokens the model has no embedding for. An empty set of allowed tokens
            # should be unreachable; stopping is the safe way out of one.
            keep = [i for i in allowed if i < scores.shape[-1]] or [self.eos_token_id]
            keep_index = torch.as_tensor(keep, dtype=torch.long, device=scores.device)
            mask.fill_(float("-inf"))
            mask.index_fill_(0, keep_index, 0.0)
            scores[row] += mask

        return scores

    def _read_state(self, generated: str, answer: str) -> _AnnotationState:
        """Replay the generated text to see how much of the answer it holds, and which
        tag is open or half spelled out.

        Parameters
        ----------
        generated: str
            Text generated so far.
        answer: str
            Answer being annotated.

        Returns
        -------
        _AnnotationState
            How much of the answer is covered, and which tag is open.
        """
        state = _AnnotationState()
        index = 0

        while index < len(generated):
            if generated[index] == "<":
                legal_tags = self._legal_tags(answer=answer, state=state)

                # A tag spelled out in full moves the bracket state on
                tag = next(
                    (t for t in legal_tags if generated.startswith(t, index)), None
                )
                if tag is not None:
                    state.open_tag = tag if tag in self.OPENING_TAGS else None
                    state.chars_in_tag = 0
                    index += len(tag)
                    continue

                # A tag still being written can only sit at the very end
                if any(t.startswith(generated[index:]) for t in legal_tags):
                    state.partial_tag = generated[index:]
                    break

            # Anything else must be answer text — the mask allows nothing else
            if (
                state.answer_pos < len(answer)
                and answer[state.answer_pos] == generated[index]
            ):
                state.answer_pos += 1
                state.chars_in_tag += 1
            index += 1

        return state

    def _legal_tags(self, answer: str, state: _AnnotationState) -> tuple[str, ...]:
        """The tags that may be written at the current position.

        Parameters
        ----------
        answer: str
            Answer being annotated.
        state: _AnnotationState
            Position reached in that answer.

        Returns
        -------
        tuple[str, ...]
            Tags that may be written next.
        """
        pos = state.answer_pos

        # Spans cover whole words, so no tag may start or end inside one
        if (
            0 < pos < len(answer)
            and self.WORD_CHAR.match(answer[pos - 1])
            and self.WORD_CHAR.match(answer[pos])
        ):
            return ()

        if state.open_tag is not None:
            # Close only once the span holds answer text of its own
            return (self.TAG_PAIRS[state.open_tag],) if state.chars_in_tag else ()

        # Open only while something other than whitespace is left to wrap
        return self.OPENING_TAGS if answer[pos:].strip() else ()

    def _allowed_ids(self, answer: str, state: _AnnotationState) -> set:
        """IDs of every token that may follow the generation so far.

        Parameters
        ----------
        answer: str
            Answer being annotated.
        state: _AnnotationState
            Position reached in that answer.

        Returns
        -------
        set
            Token ids that may follow the generation so far.
        """
        legal_tags = self._legal_tags(answer=answer, state=state)

        if state.partial_tag:
            # Mid-tag: only tokens that continue a tag matching what is written so far
            allowed = set()
            for tag in legal_tags:
                if tag.startswith(state.partial_tag):
                    allowed |= self._tokens_starting(tag[len(state.partial_tag) :])
            return allowed

        remaining = answer[state.answer_pos :]
        allowed = self._tokens_starting(remaining)

        # The token opening a tag often carries the preceding space with it, so offer
        # those spellings too: "and <certain>book" reads better than "and<certain> book"
        indent = remaining[: len(remaining) - len(remaining.lstrip())]
        for tag in legal_tags:
            allowed |= self._tokens_starting(tag)
            if indent:
                allowed |= self._tokens_starting(indent + tag)

        if not remaining and state.open_tag is None:
            allowed.add(self.eos_token_id)  # stop only on a complete, closed answer

        return allowed

    def _tokens_starting(self, text: str) -> set:
        """IDs of the tokens whose text is a non-empty prefix of `text`.

        Parameters
        ----------
        text: str
            Text the next token must begin.

        Returns
        -------
        set
            Token ids whose text is a non-empty prefix of ``text``.
        """
        allowed = set()
        # Only prefixes up to the longest token in the vocabulary can be a token, so a
        # bounded slice-and-look-up replaces a scan over ~100k vocabulary entries
        for length in range(1, min(len(text), self.max_token_len) + 1):
            allowed.update(self.token_texts.get(text[:length], ()))
        return allowed

    @staticmethod
    def _vocab_text_map(tokenizer: AutoTokenizer) -> tuple[Dict[str, List[int]], int]:
        """Index the vocabulary by token text — {text: [ids spelling it]} — and return it
        together with the length of the longest token.

        This index is what makes a text-level constraint affordable. The rule to enforce
        is written in characters ("the next token must continue the remaining answer, or
        a legal tag"), so every step needs the ids of all tokens whose text is a prefix
        of some required string. Asking that of the vocabulary directly would mean
        decoding and comparing ~100k entries per sequence per step. Indexed by text, the
        only candidates are the prefixes of the required string up to the longest token,
        so `_tokens_starting` answers it with a bounded handful of dict lookups.

        Points worth knowing about how the index is built:
          - Keys are decoded text, not raw vocabulary entries. The token for " book" is
            stored as "Ġbook", which cannot be compared against answer text.
          - A text maps to a *list* of ids because several tokens can decode to the same
            string; keeping only one would silently drop legal continuations.
          - Special tokens are left out so they can never be emitted as content. EOS is
            added back deliberately in `_allowed_ids`, once the answer is complete.
          - Tokens carrying a byte fragment rather than a whole character all decode to
            the replacement character, so they are useless as continuations. Answers that
            would need them are caught in `__init__` and left unconstrained.
          - Building the index walks the whole vocabulary (~150 ms) while a processor is
            constructed per generate() call, hence the cache. It only depends on the
            tokenizer, so the key is that tokenizer's identity and size.

        Parameters
        ----------
        tokenizer: AutoTokenizer
            Tokenizer whose vocabulary is indexed.

        Returns
        -------
        tuple[Dict[str, List[int]], int]
            Token ids by the text they spell, and the vocabulary size.
        """
        cache = ConstrainedAnnotationLogitsProcessor.VOCAB_TEXT_MAPS
        key = f"{tokenizer.name_or_path}:{len(tokenizer)}"

        if key not in cache:
            special_ids = set(tokenizer.all_special_ids)
            text_to_ids = defaultdict(list)
            for token, token_id in tokenizer.get_vocab().items():
                if token_id in special_ids:
                    continue
                text = tokenizer.convert_tokens_to_string([token])
                if text:
                    text_to_ids[text].append(token_id)
            cache[key] = (text_to_ids, max(len(text) for text in text_to_ids))

        return cache[key]


def _lit(s: str) -> str:
    """Quote a string as an EBNF string literal.

    Parameters
    ----------
    s: str
        Text the literal stands for.

    Returns
    -------
    str
        The text in double quotes, with backslashes, quotes and line breaks escaped.
    """
    s = (
        s.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{s}"'


def build_grammar(text: str, tags: list[str], unit: str = r"\S+") -> str:
    """Write the EBNF grammar of a text with tags inserted at its unit boundaries.

    The grammar forces a model to reproduce the text verbatim while letting it insert
    XML tags:

    * the text itself, its units and the exact whitespace between them, cannot change;
    * an opening tag may only stand directly before a unit, a closing tag directly
      after one;
    * tags are flat: no nesting, every tag holds at least one unit, every tag is closed.

    The grammar is right-linear, effectively a DFA, so its size is
    O(number of units * number of tags).

    Parameters
    ----------
    text: str
        Text to reproduce, taken without its surrounding whitespace.
    tags: list[str]
        Names of the tags that may be inserted, without their angle brackets.
    unit: str
        Regex of one taggable unit; tags can only go between units. The default makes
        every run of non-whitespace a unit; ``r"\\w+|[^\\w\\s]"`` also allows tags
        between a word and its punctuation.

    Returns
    -------
    str
        The grammar, one rule per line, starting from ``root``.
    """
    text = text.strip()
    units = list(re.finditer(pattern=unit, string=text))
    if not units:
        raise ValueError("text has no taggable units")
    words = [match.group() for match in units]
    # gaps[i] is the exact text between unit i and unit i + 1, "" for sub-word units
    gaps = [text[units[i].end() : units[i + 1].start()] for i in range(len(units) - 1)]
    if text[: units[0].start()] or text[units[-1].end() :]:
        raise ValueError("unit regex must cover the start and end of the text")

    open_ = [_lit(s=f"<{tag}>") for tag in tags]
    close = [_lit(s=f"</{tag}>") for tag in tags]
    num_units, rules = len(words), ["root ::= o0"]

    def seq(*parts: str) -> str:
        """Join the parts of a rule, leaving out the empty ones.

        Parameters
        ----------
        *parts: str
            Literals and rule names in order; empty gaps come as ``""`` literals.

        Returns
        -------
        str
            The parts that stand for some text, separated by spaces.
        """
        return " ".join(part for part in parts if part and part != '""')

    for i in range(num_units):
        word = _lit(s=words[i])
        last = i == num_units - 1
        gap = None if last else _lit(s=gaps[i])
        # o{i}: before unit i, outside any tag
        alternatives = [seq(word, "" if last else f"a{i}")]
        alternatives += [seq(open_[k], word, f"b{i}_{k}") for k in range(len(tags))]
        rules.append(f"o{i} ::= " + " | ".join(alternatives))
        # a{i}: after unit i, outside any tag -> the gap, then the next unit
        if not last:
            rules.append(f"a{i} ::= " + seq(gap, f"o{i + 1}"))
        for k in range(len(tags)):
            # b{i}_{k}: after unit i, inside tag k -> close it, or go on inside it
            if last:
                rules.append(f"b{i}_{k} ::= {close[k]}")
            else:
                rules.append(
                    f"b{i}_{k} ::= "
                    + seq(close[k], f"a{i}")
                    + " | "
                    + seq(gap, f"c{i + 1}_{k}")
                )
            # c{i}_{k}: before unit i, inside tag k, which only i > 0 can be
            if i > 0:
                rules.append(f"c{i}_{k} ::= " + seq(word, f"b{i}_{k}"))

    return "\n".join(rules)
