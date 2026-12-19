"""
Reading and writing the <certain>/<uncertain> tags of a response.

A tagged response marks stretches of its text as certain or uncertain. The functions
here tidy a response's tags, find its tagged spans, label its words by their tag, and
place tags around the stretches claims were quoted from. They take and return plain
values, and are shared by the silver tags (src/tagging/silver.py), the evaluation
(src/tagging/evaluation.py) and the tagging approaches of run_tagging_experiments.py.
"""

# STD
import re


TAGS = ("certain", "uncertain")


# Any opening or closing <certain>/<uncertain> tag, in any case: models write
# "<Certain>" now and then
TAG_PATTERN = re.compile(r"</?(?:certain|uncertain)>", re.IGNORECASE)


def clean_tagged_response(response: str) -> str:
    """Flatten nested spans, drop unmatched tags and merge adjacent spans of one tag.

    1. A span inside another, where both are opened and closed in order, gives up its
       tags to the outer span, of whichever tag, e.g.
       ``"<uncertain>Filmed in <certain>London</certain>.</uncertain>"`` becomes
       ``"<uncertain>Filmed in London.</uncertain>"``.
    2. Unclosed opening tags and orphan closing tags are removed. At most one tag is
       open at a time: an opening tag is unclosed when another tag opens before its
       closing tag, and a closing tag is an orphan unless it closes the open tag.
    3. Spans of the same tag separated only by whitespace become one span, e.g.
       ``"<certain>the</certain> <certain>house</certain>"`` becomes
       ``"<certain>the house</certain>"``.

    Parameters
    ----------
    response: str
        Tagged response to tidy.

    Returns
    -------
    str
        The response with adjacent same-tag spans merged and stray markup dropped.
    """
    tokens: list[tuple[str, str]] = []  # (kind, value); kind is text, open or close
    last_end = 0
    for match in TAG_PATTERN.finditer(response):
        tokens.append(("text", response[last_end : match.start()]))
        tag = match.group()
        tokens.append(("close" if tag.startswith("</") else "open", tag))
        last_end = match.end()
    tokens.append(("text", response[last_end:]))

    # The pairs of an opening tag and the closing tag that closes it while it is the
    # innermost one open. A closing tag of another kind closes nothing, which leaves
    # its tags to the unmatched-tag step.
    pairs, stack = [], []
    for index, (kind, value) in enumerate(tokens):
        if kind == "open":
            stack.append(index)
        elif (
            kind == "close"
            and stack
            and tokens[stack[-1]][1][1:-1].lower() == value[2:-1].lower()
        ):
            pairs.append((stack.pop(), index))
    for open_index, close_index in pairs:
        if any(
            outer_open < open_index and close_index < outer_close
            for outer_open, outer_close in pairs
        ):
            tokens[open_index] = tokens[close_index] = ("text", "")

    valid = [True] * len(tokens)
    open_index = None  # index of the opening tag still unmatched
    for index, (kind, value) in enumerate(tokens):
        if kind == "open":
            if open_index is not None:
                valid[open_index] = False  # never closed
            open_index = index
        elif kind == "close":
            if (
                open_index is not None
                and tokens[open_index][1][1:-1].lower() == value[2:-1].lower()
            ):
                open_index = None
            else:
                valid[index] = False  # orphan closing tag
    if open_index is not None:  # the last opener was never closed
        valid[open_index] = False

    cleaned = "".join(value for keep, (_, value) in zip(valid, tokens) if keep)

    for tag in TAGS:
        pattern = re.compile(rf"</{tag}>(\s*)<{tag}>", re.IGNORECASE)
        previous = None
        while previous != cleaned:
            previous = cleaned
            cleaned = pattern.sub(r"\1", cleaned)

    return cleaned


def find_tagged_spans(response: str) -> list[tuple[str, str]]:
    """Find every closed tag span of a response.

    Parameters
    ----------
    response: str
        Tagged response to read.

    Returns
    -------
    list[tuple[str, str]]
        One (tag, enclosed text) pair per span, the spans of each tag in the order
        they appear.
    """
    return [
        (tag, inner)
        for tag in TAGS
        for inner in re.findall(rf"<{tag}>(.*?)</{tag}>", response, re.DOTALL)
    ]


def tag_words(response: str) -> tuple[list[str], list[str]]:
    """Split a tagged response into words and give each the label of its tag.

    Words are what whitespace separates once the tags are taken out, so a tag set
    inside a word does not split it; such a word carries the tag open where it starts.
    Labels follow the BIO scheme of sequence tagging: the first word of a span is
    "B-certain" or "B-uncertain", the further words of the span "I-certain" or
    "I-uncertain", and a word outside every span "O".

    Parameters
    ----------
    response: str
        Tagged response to split, tidied by clean_tagged_response() first.

    Returns
    -------
    tuple[list[str], list[str]]
        The words of the response without its tags, and one label per word.
    """
    words, labels = [], []
    open_tags = []  # innermost last
    opens_span = False  # whether the next word is the first of its span
    in_word = False

    # Splitting on a pattern with a group keeps the tags, between the texts
    for piece in re.split(
        f"({TAG_PATTERN.pattern})",
        clean_tagged_response(response=response),
        flags=re.IGNORECASE,
    ):
        if TAG_PATTERN.fullmatch(piece):
            if piece.startswith("</"):
                open_tags.pop()
            else:
                open_tags.append(piece[1:-1].lower())
                opens_span = True
            continue

        for chunk in re.findall(r"\s+|\S+", piece):
            if chunk.isspace():
                in_word = False
            elif in_word:
                words[-1] += chunk
            else:
                words.append(chunk)
                labels.append(
                    ("B-" if opens_span else "I-") + open_tags[-1] if open_tags else "O"
                )
                opens_span = False
                in_word = True

    return words, labels


def insert_claim_tags(response: str, claims: list[dict]) -> str:
    """Wrap the stretch of a response each claim was quoted from in the claim's tag.

    Every character of a located claim's stretch carries its tag; where stretches of a
    certain and an uncertain claim overlap, the overlap is uncertain, as part of what
    it states is not certain. Each run of characters carrying one tag becomes one span,
    without the whitespace at either of its ends.

    Parameters
    ----------
    response: str
        Untagged response the claims were extracted from.
    claims: list[dict]
        Claims of the response, each with the "start" and "end" character offsets of
        its stretch, None when it was not located, and its "tag", "certain" or
        "uncertain".

    Returns
    -------
    str
        The response with its located claims tagged.
    """
    labels = [None] * len(response)
    for claim in claims:
        if claim["start"] is None:
            continue
        for position in range(claim["start"], claim["end"]):
            if labels[position] != "uncertain":
                labels[position] = claim["tag"]
    # Whitespace keeps its tag only between two characters of that tag, so that a span
    # starts and ends on a word, as the tagging grammar asks of a model's spans. The
    # label of the nearest character that is not whitespace, before and after each
    # position, comes from one pass in either direction.
    before, after = [None] * len(response), [None] * len(response)
    for position in range(1, len(response)):
        before[position] = (
            before[position - 1]
            if response[position - 1].isspace()
            else labels[position - 1]
        )
    for position in range(len(response) - 2, -1, -1):
        after[position] = (
            after[position + 1]
            if response[position + 1].isspace()
            else labels[position + 1]
        )
    labels = [
        label
        if not character.isspace() or before[position] == label == after[position]
        else None
        for position, (character, label) in enumerate(zip(response, labels))
    ]

    pieces = []
    open_tag = None
    for character, label in zip(response, labels):
        if label != open_tag:
            if open_tag is not None:
                pieces.append(f"</{open_tag}>")
            if label is not None:
                pieces.append(f"<{label}>")
            open_tag = label
        pieces.append(character)
    if open_tag is not None:
        pieces.append(f"</{open_tag}>")

    return "".join(pieces)
