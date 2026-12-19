"""
Claim extraction with the Claimify pipeline (Metropolitansky & Larson, 2025).

Adapted from the implementation in ClaimsMCP by Adam Gustavsson, licensed under the
Apache License 2.0: https://github.com/AdamGustavsson/ClaimsMCP/blob/main/test_claimify.py
Its three stages and their prompts are kept; here the stages run through an
LLMClient, one request per response rather than per sentence, disambiguation is
skipped for sentences that cannot need it, and each claim is quoted and located in its
response.

``extract_claims()`` is the entry point. A response is split into sentences, each
paragraph or list item on its own, and its sentences pass three stages:

1. Selection keeps the sentences holding a specific and verifiable proposition,
   reduced to their verifiable part.
2. Disambiguation rewrites a kept sentence to stand on its own, and drops one whose
   ambiguity the response cannot resolve. A sentence without a word that can point
   elsewhere (REFERENTIAL_PATTERN: a pronoun, a demonstrative, a relative time or
   place, or an acronym) skips it unchanged.
3. Decomposition splits a disambiguated sentence into its claims, and quotes for each
   claim its minimal informative span in the sentence's original wording: the name,
   date, number or short phrase the claim hinges on, or the shortest clause stating a
   claim that hinges on none. ``locate_quote()`` finds the quote in the response.

A stage is one request per response, holding the question, the whole response and its
sentences still in play as a numbered list, and asking for one reply per sentence. The
requests of all responses go out as one batched call through an LLMClient, which a
GeminiClient can send as a job of the Batch API. The model replies with the JSON object
that the stage's system prompt and CLAIMIFY_BATCH_INSTRUCTIONS spell out, read into the
stage's response model; a sentence without a reply that parses is dropped. The prompts
are in src/prompts/claimify.py.
"""

# STD
from dataclasses import MISSING, dataclass, fields
import json
import re

# EXT
import nltk

# PROJECT
from . import defaults
from .client import LLMClient, sample_in_batches
from .prompts import (
    CLAIMIFY_BATCH_INSTRUCTIONS,
    CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT,
    CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT,
    CLAIMIFY_QUOTE_INSTRUCTIONS,
    CLAIMIFY_SELECTION_SYSTEM_PROMPT,
    CLAIMIFY_USER_PROMPT,
)

# Words that can only be understood through the rest of the response, which a sentence
# needs to hold to go through disambiguation: pronouns, demonstratives and references
# to other parts of the text or to a time or place given elsewhere, in any case, and
# acronyms, in capitals only
REFERENTIAL_PATTERN = re.compile(
    r"\b(?i:he|she|it|they|him|her|them|his|hers|its|their|theirs|this|that|these|"
    r"those|such|former|latter|above|below|aforementioned|same|other|others|another|"
    r"there|then|here|earlier|later|previous|previously|following|next|last)\b"
    r"|\b[A-Z]{2,}s?\b"
)

# Characters of a quote that the response may write typographically, with the pattern
# matching any of their forms
EQUIVALENT_CHARACTERS = {
    character: pattern
    for characters, pattern in [
        ("'’‘", "['’‘]"),
        ('"“”', '["“”]'),
        ("-–—", "[-–—]"),
    ]
    for character in characters
}

# Selection's verdict on a sentence that holds a claim
VERIFIABLE = "Contains a specific and verifiable proposition"
# Disambiguation's answer for a sentence whose ambiguity it cannot resolve
UNRESOLVABLE = "Cannot be decontextualized"


# Replies of the stages, each sentence's reply holding the fields of the JSON object its
# system prompt asks for that the pipeline reads; the model's reasoning is left out


@dataclass
class SelectionResponse:
    """Reply of the selection stage on one sentence."""

    # Number of the sentence in the request's list, counted from 1
    index: int
    final_submission: str
    # The verifiable part of the sentence, "remains unchanged" or "None"
    sentence_with_only_verifiable_information: str | None = None


@dataclass
class DisambiguationResponse:
    """Reply of the disambiguation stage on one sentence."""

    index: int
    decontextualized_sentence: str | None = None


@dataclass
class DecomposedClaim:
    """One claim of a decomposition."""

    text: str
    # Minimal informative span of the claim in the sentence's wording in the response:
    # the name, date, number or short phrase it hinges on, or the shortest clause
    # stating a claim that hinges on none
    quote: str | None = None


@dataclass
class DecompositionResponse:
    """Reply of the decomposition stage on one sentence."""

    index: int
    final_claims: list[DecomposedClaim]


def parse_reply(result: object, response_model: type) -> object | None:
    """Read one object of a stage's reply into the stage's dataclass.

    Every field of the dataclass is taken from the key of its name, and has to hold a
    value of the field's type; a field with a default may be missing. The claims of a
    decomposition are read the same way, one by one, leaving out those that do not fit.

    Parameters
    ----------
    result: object
        One object of the reply's "results", as json.loads() read it.
    response_model: type
        Dataclass the object is read into.

    Returns
    -------
    object | None
        The dataclass, or None when the object does not fit it.
    """
    if not isinstance(result, dict):
        return None
    values = {}
    for field in fields(response_model):
        value = result.get(field.name, field.default)
        if value is MISSING:
            return None
        if field.type == list[DecomposedClaim]:
            if not isinstance(value, list):
                return None
            value = [
                claim
                for claim in (
                    parse_reply(result=item, response_model=DecomposedClaim)
                    for item in value
                )
                if claim is not None
            ]
        elif not isinstance(value, field.type):
            return None
        values[field.name] = value
    return response_model(**values)


def locate_quote(quote: str, response: str, start: int) -> tuple[int, int] | None:
    """Locate a claim's quote in its response.

    The quote matches when the response holds its words in order, with any markdown
    emphasis the model left out between its characters, any whitespace for its
    whitespace, a typographic quotation mark or dash for its plain one, and any stretch
    of a line for an ellipsis the model shortened it with. The span starts and ends on
    the quote's own characters, leaving out emphasis around it. It is looked for from
    its sentence on first, and anywhere in the response when not found there.

    Parameters
    ----------
    quote: str
        The quote the decomposition gave for the claim.
    response: str
        The response the claim was extracted from.
    start: int
        Character offset of the claim's sentence in the response.

    Returns
    -------
    tuple[int, int] | None
        Character offsets of the start and end of the quote in the response, or None
        when the response does not hold it.
    """
    parts = [part.strip() for part in re.split(r"\.\.\.|…", quote) if part.strip()]
    if not parts:
        return None
    pattern = re.compile(
        r"[^\n]*?".join(
            r"[*_`]*".join(
                r"\s+"
                if character.isspace()
                else EQUIVALENT_CHARACTERS.get(character, re.escape(character))
                for character in part
            )
            for part in parts
        )
    )
    match = pattern.search(response, start) or pattern.search(response)
    return match.span() if match else None


def run_stage(
    client: LLMClient,
    units: list[dict],
    system_prompt: str,
    response_model: type,
    model_identifier: str,
    batch_size: int,
    desc: str,
    with_originals: bool = False,
) -> list[list[object | None]]:
    """Run one stage on the sentences of every response given, one request per response.

    Parameters
    ----------
    client: LLMClient
        Client serving the model.
    units: list[dict]
        Responses to run the stage on, each with its "question", its "response" and
        its "sentences" in play, of which it needs at least one, each with its "text"
        and its "original" wording in the response.
    system_prompt: str
        The stage's system prompt, which CLAIMIFY_BATCH_INSTRUCTIONS is appended to.
    response_model: type
        Dataclass the stage's reply on one sentence is read into.
    model_identifier: str
        Model to run the stage with.
    batch_size: int
        Responses per batched call.
    desc: str
        Label of the stage's progress bar.
    with_originals: bool
        Whether a sentence whose text was edited is listed with its original wording.

    Returns
    -------
    list[list[object | None]]
        Per response, in the order given, the parsed reply on each of its sentences,
        or None for a sentence without a reply that parses.
    """
    completions = sample_in_batches(
        client=client,
        messages_list=[
            [
                {
                    "role": "user",
                    "content": CLAIMIFY_USER_PROMPT.format(
                        question=unit["question"],
                        response=unit["response"],
                        sentences="\n".join(
                            f"{index}. {sentence['text']}"
                            + (
                                f"\n   Original: {sentence['original']}"
                                if with_originals
                                and sentence["text"] != sentence["original"]
                                else ""
                            )
                            for index, sentence in enumerate(unit["sentences"], start=1)
                        ),
                    ),
                }
            ]
            for unit in units
        ],
        model_identifier=model_identifier,
        temperature=0,
        # A cap is no price, so the stage's longest list sets it for every request
        max_tokens=defaults.shared.CLAIMIFY_MAX_TOKENS_PER_SENTENCE
        * max((len(unit["sentences"]) for unit in units), default=1),
        batch_size=batch_size,
        desc=desc,
        system=system_prompt + CLAIMIFY_BATCH_INSTRUCTIONS,
    )
    replies = []
    for unit, completion in zip(units, completions):
        unit_replies = [None] * len(unit["sentences"])
        # The object, without any code fence or text the model puts around it
        start, end = completion.text.find("{"), completion.text.rfind("}")
        try:
            results = json.loads(completion.text[start : end + 1])["results"]
        except (json.JSONDecodeError, KeyError, TypeError):
            results = []
        for result in results:
            reply = parse_reply(result=result, response_model=response_model)
            if reply is not None and 1 <= reply.index <= len(unit["sentences"]):
                unit_replies[reply.index - 1] = reply
        replies.append(unit_replies)
    return replies


def extract_claims(
    client: LLMClient,
    questions: list[str],
    responses: list[str],
    model_identifier: str,
    batch_size: int,
) -> list[list[dict]]:
    """Extract the claims of each response with the Claimify pipeline.

    Each claim comes with the quote of the response it was decomposed from, which
    locate_quote() locates in the response.

    Parameters
    ----------
    client: LLMClient
        Client serving the model.
    questions: list[str]
        The question each response answers.
    responses: list[str]
        Responses to extract the claims of.
    model_identifier: str
        Model to run the stages with.
    batch_size: int
        Responses per batched call.

    Returns
    -------
    list[list[dict]]
        Per response, in the order given, its claims, each listed once with its
        "text", its "quote", and the "start" and "end" character offsets of the quote
        in the response, None when the quote is not part of the response.
    """
    try:
        nltk.data.find("tokenizers/punkt_tab")
    except LookupError:
        nltk.download("punkt_tab", quiet=True)

    # One unit per response, whose sentences in play each stage narrows down and
    # rewrites, and whose "ambiguous" ones go through disambiguation. A sentence keeps
    # its "original" wording in the response.
    units = [
        {
            "question": question,
            "response": response,
            "sentences": [
                {"text": sentence, "original": sentence}
                for sentence in dict.fromkeys(
                    sentence
                    for paragraph in response.split("\n")
                    if paragraph.strip()
                    for sentence in nltk.sent_tokenize(paragraph)
                )
            ],
            "claims": {},
        }
        for question, response in zip(questions, responses)
    ]
    stage_kwargs = dict(
        client=client, model_identifier=model_identifier, batch_size=batch_size
    )

    in_play = [unit for unit in units if unit["sentences"]]
    for unit, replies in zip(
        in_play,
        run_stage(
            units=in_play,
            system_prompt=CLAIMIFY_SELECTION_SYSTEM_PROMPT,
            response_model=SelectionResponse,
            desc="Selection",
            **stage_kwargs,
        ),
    ):
        selected = []
        for sentence, reply in zip(unit["sentences"], replies):
            if reply is None or reply.final_submission != VERIFIABLE:
                continue
            verifiable = reply.sentence_with_only_verifiable_information
            if verifiable is not None and verifiable.lower() == "none":
                continue
            if verifiable is not None and verifiable.lower() != "remains unchanged":
                sentence["text"] = verifiable
            selected.append(sentence)
        unit["sentences"] = selected

    # Only the sentences with a word pointing elsewhere are disambiguated
    for unit in units:
        unit["ambiguous"] = [
            sentence
            for sentence in unit["sentences"]
            if REFERENTIAL_PATTERN.search(sentence["text"])
        ]
    in_play = [unit for unit in units if unit["ambiguous"]]
    for unit, replies in zip(
        in_play,
        run_stage(
            units=[{**unit, "sentences": unit["ambiguous"]} for unit in in_play],
            system_prompt=CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT,
            response_model=DisambiguationResponse,
            desc="Disambiguation",
            **stage_kwargs,
        ),
    ):
        # A sentence that cannot be disambiguated is left without text, and dropped
        for sentence, reply in zip(unit["ambiguous"], replies):
            sentence["text"] = (
                None
                if reply is None
                or not reply.decontextualized_sentence
                or reply.decontextualized_sentence == UNRESOLVABLE
                else reply.decontextualized_sentence
            )
        unit["sentences"] = [
            sentence for sentence in unit["sentences"] if sentence["text"]
        ]

    in_play = [unit for unit in units if unit["sentences"]]
    for unit, replies in zip(
        in_play,
        run_stage(
            units=in_play,
            system_prompt=CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT
            + CLAIMIFY_QUOTE_INSTRUCTIONS,
            response_model=DecompositionResponse,
            desc="Decomposition",
            with_originals=True,
            **stage_kwargs,
        ),
    ):
        for sentence, reply in zip(unit["sentences"], replies):
            if reply is None:
                continue
            sentence_start = max(unit["response"].find(sentence["original"]), 0)
            for claim in reply.final_claims:
                span = (
                    locate_quote(
                        quote=claim.quote,
                        response=unit["response"],
                        start=sentence_start,
                    )
                    if claim.quote
                    else None
                )
                # The first decomposition of a claim names its quote
                unit["claims"].setdefault(
                    claim.text,
                    {
                        "text": claim.text,
                        "quote": claim.quote,
                        "start": span[0] if span else None,
                        "end": span[1] if span else None,
                    },
                )

    return [list(unit["claims"].values()) for unit in units]
