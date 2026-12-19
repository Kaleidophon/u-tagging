"""
Evaluation of responses tagged with <certain>/<uncertain>.

A record is a dict carrying "response", the tagged response, and the "judge_samples"
of its item: stochastic samples of the target model that no approach sees, which the
tags are evaluated against.

Every aspect comes as a pair. A measurement is taken once per record and stored on it;
``summarize_<aspect>()`` turns records carrying those measurements into metric values.

    aspect            measurement on the record                  measured by
    tag usage         "tag_usage": tag and character counts      measure_tag_usage()
    tag faithfulness  "silver_tagged_response": the response,    produce_silver_tags()
                      untagged, with the silver tags its claims  (src/tagging/silver.py)
                      call for, and its "silver_claims"
    tag               "silver_claims": the share of the judge    produce_silver_tags()
    appropriateness   samples supporting each claim, split
                      along the response's tagged spans by
                      split_tag_spans()

The appropriateness splits every tagged span into the silver claims it holds, each
counting with its own support, and gives a span holding none a support of 0.

The summarize functions compute the metrics from the stored measurements without
another model call, so a significance test can resample the records and summarize each
resample. ``bootstrap_tag_faithfulness()`` gives the word-level F1 of faithfulness and
the appropriateness for many resamples at once, reading every record only once.
"""

# STD
import re

# EXT
import numpy as np
from seqeval.metrics import accuracy_score

# PROJECT
from .tags import (
    TAG_PATTERN,
    TAGS,
    clean_tagged_response,
    find_tagged_spans,
    tag_words,
)


def support_auroc(
    certain_supports: list[float], uncertain_supports: list[float]
) -> float:
    """AUROC of a claim's support as a score telling certain from uncertain claims.

    Every claim tagged certain is paired with every claim tagged uncertain. The AUROC
    is the share of pairs in which the certain claim has the higher support, a tie
    counting as half a pair. It is 1 when every certain claim is better supported than
    every uncertain one, 0.5 when support says nothing about the tag, and 0.5 as well
    when either tag has no claim.

    Parameters
    ----------
    certain_supports: list[float]
        Support of each claim tagged certain.
    uncertain_supports: list[float]
        Support of each claim tagged uncertain.

    Returns
    -------
    float
        The AUROC, above 0.5 when certain goes with the better supported claims.
    """
    if not certain_supports or not uncertain_supports:
        return 0.5

    differences = np.subtract.outer(certain_supports, uncertain_supports)
    return float(np.mean((differences > 0) + 0.5 * (differences == 0)))


def get_candidate_response(record: dict) -> str:
    """The candidate response a result record tags.

    Results files store it under "candidate_response" or "base_response".

    Parameters
    ----------
    record: dict
        Result record of one item.

    Returns
    -------
    str
        The candidate response.
    """
    return record.get("candidate_response", record.get("base_response"))


def is_candidate_rewritten(tagged_response: str, candidate_response: str) -> bool:
    """Whether a tagged response changes the text of the candidate response it tags.

    The two are compared without the tags and up to whitespace, so that tags placed
    between words or across a line break leave the text as it is.

    Parameters
    ----------
    tagged_response: str
        Response with its claims tagged.
    candidate_response: str
        Untagged response it was asked to tag.

    Returns
    -------
    bool
        True when the text differs.
    """
    return " ".join(TAG_PATTERN.sub("", tagged_response).split()) != " ".join(
        candidate_response.split()
    )


def measure_tag_usage(records: list[dict]) -> list[dict]:
    """Count the tags of each response and the characters they enclose.

    Parameters
    ----------
    records: list[dict]
        Records to read, each carrying "response".

    Returns
    -------
    list[dict]
        Per record, in the order given: "num_certain_open", "num_certain_close",
        "num_uncertain_open" and "num_uncertain_close", the occurrences of each tag;
        "num_tagged_chars", the characters inside the spans the evaluation reads,
        those clean_tagged_response() leaves; "num_chars", the length of the
        response without its tags, so that a response tagged whole is covered whole;
        and "num_tagged_words" and "num_words", the same in the words tag_words()
        splits the response into, the words word-level F1 is computed on.
    """
    return [
        {
            "num_certain_open": record["response"].count("<certain>"),
            "num_certain_close": record["response"].count("</certain>"),
            "num_uncertain_open": record["response"].count("<uncertain>"),
            "num_uncertain_close": record["response"].count("</uncertain>"),
            "num_tagged_chars": sum(
                len(inner)
                for _, inner in find_tagged_spans(
                    response=clean_tagged_response(response=record["response"])
                )
            ),
            "num_chars": len(TAG_PATTERN.sub("", record["response"])),
            "num_tagged_words": sum(label != "O" for label in labels),
            "num_words": len(labels),
        }
        for record in records
        for labels in [tag_words(response=record["response"])[1]]
    ]


def summarize_tag_usage(records: list[dict]) -> dict[str, float]:
    """How much the responses are tagged, with which tags and how well-formed.

    Parameters
    ----------
    records: list[dict]
        Records carrying "tag_usage".

    Returns
    -------
    dict[str, float]
        "percentage_responses_with_tags", the share of responses with at least one
        opening tag; "percentage_certain_tags" and "percentage_uncertain_tags", the
        share of opening tags of each kind; "avg_tags_per_response";
        "avg_char_coverage" and "avg_word_coverage", the mean share of a response's
        characters and of its words inside tags; and
        "percentage_correctly_closed", the share of opening tags with a closing tag.
    """
    usages = [record["tag_usage"] for record in records]
    num_open_per_response = [
        usage["num_certain_open"] + usage["num_uncertain_open"] for usage in usages
    ]
    num_certain_open = sum(usage["num_certain_open"] for usage in usages)
    num_uncertain_open = sum(usage["num_uncertain_open"] for usage in usages)
    num_open = num_certain_open + num_uncertain_open
    num_correctly_closed = sum(
        min(usage["num_certain_open"], usage["num_certain_close"])
        + min(usage["num_uncertain_open"], usage["num_uncertain_close"])
        for usage in usages
    )

    return {
        "percentage_responses_with_tags": sum(
            num_open_in_response > 0 for num_open_in_response in num_open_per_response
        )
        / len(usages),
        "percentage_certain_tags": num_certain_open / num_open if num_open else 0.0,
        "percentage_uncertain_tags": (
            num_uncertain_open / num_open if num_open else 0.0
        ),
        "avg_tags_per_response": float(np.mean(num_open_per_response)),
        "avg_char_coverage": float(
            np.mean(
                [
                    usage["num_tagged_chars"] / usage["num_chars"]
                    if usage["num_chars"]
                    else 0.0
                    for usage in usages
                ]
            )
        ),
        "avg_word_coverage": float(
            np.mean(
                [
                    usage["num_tagged_words"] / usage["num_words"]
                    if usage["num_words"]
                    else 0.0
                    for usage in usages
                ]
            )
        ),
        "percentage_correctly_closed": (
            num_correctly_closed / num_open if num_open else 1.0
        ),
    }


def label_words(record: dict) -> tuple[list[str], list[str]]:
    """Label the words of a response with its tags and with its silver tags.

    Parameters
    ----------
    record: dict
        Record carrying the tagged "response" and the "silver_tagged_response" of the
        same text.

    Returns
    -------
    tuple[list[str], list[str]]
        Per word, the BIO label tag_words() reads off the silver tags, the reference,
        and the one it reads off the model's tags.

    Raises
    ------
    ValueError
        When the two responses do not hold the same words.
    """
    words, model_labels = tag_words(response=record["response"])
    silver_words, silver_labels = tag_words(response=record["silver_tagged_response"])
    if words != silver_words:
        raise ValueError(
            "The silver tags were placed on another text than the tagged response: "
            f"{record['silver_tagged_response']!r} against {record['response']!r}."
        )
    return silver_labels, model_labels


def count_tagged_words(silver_labels: list[str], model_labels: list[str]) -> np.ndarray:
    """Count, per tag, the words the reference and the model give it, and both.

    A word's tag is its label without the BIO prefix, so that where a span starts or
    ends does not matter, only which words it covers.

    Parameters
    ----------
    silver_labels: list[str]
        BIO label of every word read off the silver tags, the reference.
    model_labels: list[str]
        BIO label of every word read off the model's tags.

    Returns
    -------
    np.ndarray
        Of shape (3, len(TAGS)): per tag of TAGS, the words the reference gives it,
        those the model gives it, and those both give it.
    """
    counts = np.zeros((3, len(TAGS)))
    for silver_label, model_label in zip(silver_labels, model_labels):
        for index, tag in enumerate(TAGS):
            counts[:, index] += (
                silver_label[2:] == tag,
                model_label[2:] == tag,
                silver_label[2:] == model_label[2:] == tag,
            )
    return counts


def word_f1(counts: np.ndarray) -> float:
    """Macro F1 of the words' tags from their counts per tag.

    The F1 of a tag is 2 * words both give it / (words the reference gives it + words
    the model gives it). It is averaged over the tags that the reference or the model
    gives a word, as seqeval and scikit-learn average over the labels present.

    Parameters
    ----------
    counts: np.ndarray
        Of shape (3, len(TAGS)), as count_tagged_words() gives them, or summed over
        responses.

    Returns
    -------
    float
        The macro F1, 0 when neither side gives any word a tag.
    """
    true, predicted, matching = counts
    present = true + predicted > 0
    return (
        float(np.mean(2 * matching[present] / (true + predicted)[present]))
        if present.any()
        else 0.0
    )


def summarize_tag_faithfulness(records: list[dict]) -> dict[str, float]:
    """How faithful the tags of the responses are to the evidence of the judge samples.

    The model's tags are scored word by word against the silver tags: every word of a
    response has the label tag_words() reads off the model's tags and the one it reads
    off the silver tags, which is the reference. The F1 asks only whether a word gets
    the reference's tag, so that a span covering part of a reference span, or more
    than it, gets credit for the words it shares with it, rather than none unless both
    of its ends match. It is computed per response and averaged over the responses,
    so that every item weighs the same however long its response; a response in which
    neither the model nor the reference tags a word has no F1 and is left out of the
    average.

    Parameters
    ----------
    records: list[dict]
        Records carrying "response" and "silver_tagged_response".

    Returns
    -------
    dict[str, float]
        "word_accuracy_tags", over all words, the share whose BIO label is the
        reference's; and "word_f1_tags", the mean over the responses of the word_f1()
        of their words' tags, each counted as count_tagged_words() counts them; 0
        when no response has a tagged word.
    """
    silver_labels, model_labels = zip(
        *(label_words(record=record) for record in records)
    )
    word_counts = np.array(
        [
            count_tagged_words(silver_labels=silver, model_labels=model)
            for silver, model in zip(silver_labels, model_labels)
        ]
    ).reshape(len(records), 3, len(TAGS))
    f1_per_record, is_tagged = per_record_word_f1(word_counts=word_counts)

    return {
        "word_accuracy_tags": float(
            accuracy_score(y_true=list(silver_labels), y_pred=list(model_labels))
        ),
        "word_f1_tags": (
            float(f1_per_record[is_tagged].mean()) if is_tagged.any() else 0.0
        ),
    }


def per_record_word_f1(word_counts: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The word_f1() of every response, and which responses have a tagged word.

    Parameters
    ----------
    word_counts: np.ndarray
        Of shape (number of responses, 3, len(TAGS)): per response, its counts as
        count_tagged_words() gives them.

    Returns
    -------
    tuple[np.ndarray, np.ndarray]
        Per response, its F1; and whether the model or the reference tags any of its
        words, without which its F1 is undefined.
    """
    return (
        np.array([word_f1(counts=counts) for counts in word_counts]),
        word_counts[:, :2].sum(axis=(1, 2)) > 0,
    )


def split_tag_spans(record: dict) -> dict[str, list[float]]:
    """Supports of what a response states under each tag, its spans split into claims.

    Every tagged span of the response is broken up into the silver claims it holds, so
    that a long span counts once per claim it states rather than once in all. A span
    holds every silver claim whose quote shares a word with it, so that a span tagging
    a single word of a longer quote holds that quote's claim, and a claim shared by
    several spans counts once with each of their tags, with its own support among the
    judge samples. A span holding no silver claim counts once, with a support of 0, as
    it states no claim the judge samples could support. Silver claims held by no span
    do not count.

    Parameters
    ----------
    record: dict
        Record carrying the tagged "response", the "silver_tagged_response" of the same
        text, its "silver_claims", each with the "start" and "end" character offsets of
        its quote, None when it was not located, and its "support".

    Returns
    -------
    dict[str, list[float]]
        Per tag of TAGS, the support of every claim held by a span of that tag, and 0
        for every span of that tag holding none.

    Raises
    ------
    ValueError
        When the silver tags were placed on another text than the tagged response.
    """
    words, labels = tag_words(response=record["response"])
    text = TAG_PATTERN.sub("", record["silver_tagged_response"])
    word_matches = list(re.finditer(r"\S+", text))
    if [match.group() for match in word_matches] != words:
        raise ValueError(
            "The silver tags were placed on another text than the tagged response: "
            f"{record['silver_tagged_response']!r} against {record['response']!r}."
        )

    # The span of every word by its index into spans, None outside every span
    spans, span_of_word = [], []
    for label in labels:
        if label.startswith("B-"):
            spans.append({"tag": label[2:], "claim_supports": []})
        span_of_word.append(None if label == "O" else len(spans) - 1)

    for claim in record.get("silver_claims", ()):
        if claim.get("start") is None:
            continue
        quote_spans = [
            span_of_word[index]
            for index, match in enumerate(word_matches)
            if match.start() < claim["end"] and match.end() > claim["start"]
        ]
        for span in set(quote_spans) - {None}:
            spans[span]["claim_supports"].append(claim["support"])

    supports = {tag: [] for tag in TAGS}
    for span in spans:
        supports[span["tag"]].extend(span["claim_supports"] or [0.0])

    return supports


def summarize_tag_appropriateness(records: list[dict]) -> dict[str, float]:
    """How well the tags of the responses follow the evidence of the judge samples.

    Parameters
    ----------
    records: list[dict]
        Records carrying "response", "silver_tagged_response" and "silver_claims".

    Returns
    -------
    dict[str, float]
        "appropriateness_graded_tags", the support_auroc() of the support among the
        judge samples of what the responses state under each tag, their spans split
        into the silver claims they hold by split_tag_spans(), telling what is tagged
        certain from what is tagged uncertain, over all records.
    """
    supports = [split_tag_spans(record=record) for record in records]

    return {
        "appropriateness_graded_tags": support_auroc(
            certain_supports=[
                support for record in supports for support in record["certain"]
            ],
            uncertain_supports=[
                support for record in supports for support in record["uncertain"]
            ],
        )
    }


def bootstrap_tag_faithfulness(
    records: list[dict], draws: np.ndarray
) -> dict[str, np.ndarray]:
    """Word-level F1 and appropriateness, as summarized, on every draw of the records.

    The F1 is the one of summarize_tag_faithfulness(), the appropriateness the one of
    summarize_tag_appropriateness().

    What each metric needs is read off every record once: its F1 and whether it has
    a tagged word, the F1 of a draw being the mean over its records that do; and the
    supports by tag that split_tag_spans() gives, which a draw pools over its records
    for the AUROC. This gives what the summarize functions return for the draw.

    Parameters
    ----------
    records: list[dict]
        Records carrying "response", "silver_tagged_response" and "silver_claims".
    draws: np.ndarray
        Indices into ``records``, one row per draw; a record may appear in a row
        several times.

    Returns
    -------
    dict[str, np.ndarray]
        "word_f1_tags" and "appropriateness_graded_tags", each with one value per
        draw.
    """
    # Per record: its F1 and whether it has a tagged word, and the supports by tag of
    # what it states, its spans split into claims
    word_counts = np.array(
        [
            count_tagged_words(silver_labels=silver_labels, model_labels=model_labels)
            for silver_labels, model_labels in (
                label_words(record=record) for record in records
            )
        ]
    ).reshape(len(records), 3, len(TAGS))
    f1_per_record, is_tagged = per_record_word_f1(word_counts=word_counts)
    supports_per_record = [split_tag_spans(record=record) for record in records]

    values = {
        "word_f1_tags": [],
        "appropriateness_graded_tags": [],
    }
    for draw in draws:
        tagged_draw = draw[is_tagged[draw]]
        values["word_f1_tags"].append(
            float(f1_per_record[tagged_draw].mean()) if len(tagged_draw) else 0.0
        )
        values["appropriateness_graded_tags"].append(
            support_auroc(
                certain_supports=[
                    support
                    for index in draw
                    for support in supports_per_record[index]["certain"]
                ],
                uncertain_supports=[
                    support
                    for index in draw
                    for support in supports_per_record[index]["uncertain"]
                ],
            )
        )

    return {metric: np.array(draw_values) for metric, draw_values in values.items()}
