"""
Canaries: lightweight checks on one batch of the pipeline's output, which warn when it
shows signs of something not working. A canary neither stops the run nor changes a
record.

Each check takes the records of a batch and returns its findings, one
(problem, examples) pair per problem it found, and report_canaries() prints them. The
checks read the two kinds of record that sampling and belief state extraction produce,
whichever script runs them:

- a record holding a "query" and its "samples", as each block of get_samples() is
  turned into;
- a belief state record, holding "claims", as belief_state_record() writes it.

check_belief_states() runs every check below on such records, and
report_sample_block() on a block of samples as get_samples() hands it to its on_block
hook. A script adds the checks of its own output to their findings, as
run_tagging_experiments.detect_canaries() does for tagged responses:

- check_generations(): generations cut off at their token cap or empty, and calls too
  fast or too slow;
- check_aggregation(): belief states without claims, and claim lists the aggregation
  reply was not parsed into sensibly;
- check_identical_samples(): stochastic samples repeating each other.

flag_record() reads the same signs off one finished belief state record, item by item
rather than batch by batch: it flags every sample, claim and part of the summary that
shows one, whatever share of the batch does.
"""

# STD
from collections.abc import Callable

# EXT
from tqdm import tqdm

# PROJECT
from . import defaults
from .belief_state.base import Sample

# One problem found in a batch: what it is, and examples of it
Finding = tuple[str, list[str]]

# The parts of a belief state record whose flags say the claim entropy measurement went
# wrong rather than the item itself: the claims read back out of its summary, and the
# topics they were grouped into
MEASUREMENT_PARTS = ("topics", "topic_claim")

# What a claim read back out of a summary ends on when it is a whole sentence, in
# Latin and in CJK script
CLAIM_ENDINGS = (
    ".",
    "!",
    "?",
    '"',
    "'",
    ")",
    "*",
    "\u201d",
    "\u2019",
    "]",
    "。",
    "！",
    "？",
    "）",
    "」",
)


def collect_generations(records: list[dict], with_samples: bool = True) -> list[dict]:
    """Gather every generation of a batch of sample and belief state records.

    The generations are the samples of a record holding "samples", and the claim
    extraction and the summary of a record holding "claims". The reply the claims were
    read from is not kept, so its text is None.

    Parameters
    ----------
    records: list[dict]
        Records with a "query" and its "samples", or belief state records as
        belief_state_record() writes them.
    with_samples: bool
        Whether the samples are gathered; without them, only the claim extractions
        and summaries are.

    Returns
    -------
    list[dict]
        Per generation, its "kind", "query", "text", "latency_ms" and "truncated",
        the last two None when not known.
    """
    generations = [
        {
            "kind": "candidate response" if sample["is_candidate"] else "sample",
            "query": record["query"],
            "text": sample["text"],
            "latency_ms": sample.get("latency_ms"),
            "truncated": sample.get("truncated"),
        }
        for record in records
        if with_samples and "samples" in record
        for sample in record["samples"]
    ]
    for record in records:
        if "claims" not in record:
            continue
        generations.extend(
            {
                "kind": kind,
                "query": record["query"],
                "text": text,
                "latency_ms": record.get(f"{step}_latency_ms"),
                "truncated": record.get(f"{step}_truncated"),
            }
            for kind, step, text in (
                ("claim extraction", "claim_extraction", None),
                ("summary", "summary", record.get("summary")),
            )
        )

    return generations


def describe_generation(generation: dict) -> str:
    """Describe one generation as an example of a warning.

    Parameters
    ----------
    generation: dict
        Generation to describe, as collect_generations() gathers them.

    Returns
    -------
    str
        Its kind, its query, its latency when timed and the end of its text.
    """
    latency_ms = generation["latency_ms"]

    return (
        f"{generation['kind']} for {generation['query'][:60]!r}"
        + (f", {latency_ms:.0f} ms" if latency_ms is not None else "")
        + (f": ...{generation['text'][-60:]!r}" if generation["text"] else "")
    )


def check_generations(generations: list[dict]) -> list[Finding]:
    """Find generations cut off or empty, and calls too fast or too slow.

    Warned about are more than defaults.shared.CANARY_MAX_TRUNCATED_FRACTION of the
    generations whose truncation is known cut off at their token cap, any generation
    without text, and any call faster than defaults.shared.CANARY_MIN_LATENCY_MS or slower
    than defaults.shared.CANARY_MAX_LATENCY_MS.

    Parameters
    ----------
    generations: list[dict]
        Generations as collect_generations() gathers them, with a "kind", "query",
        "text", "latency_ms" and "truncated" each.

    Returns
    -------
    list[Finding]
        One finding per problem found.
    """
    findings = []

    flagged = [g for g in generations if g["truncated"] is not None]
    truncated = [g for g in flagged if g["truncated"]]
    if len(truncated) > defaults.shared.CANARY_MAX_TRUNCATED_FRACTION * len(flagged):
        findings.append(
            (
                f"{len(truncated)} of {len(flagged)} generation(s) were cut off at "
                f"their token cap",
                [describe_generation(generation=g) for g in truncated],
            )
        )

    with_text = [g for g in generations if g["text"] is not None]
    empty = [g for g in with_text if not g["text"].strip()]
    if empty:
        findings.append(
            (
                f"{len(empty)} of {len(with_text)} generation(s) are empty",
                [describe_generation(generation=g) for g in empty],
            )
        )

    timed = [g for g in generations if g["latency_ms"] is not None]
    for problem, off in (
        (
            f"faster than {defaults.shared.CANARY_MIN_LATENCY_MS} ms",
            [
                g
                for g in timed
                if g["latency_ms"] < defaults.shared.CANARY_MIN_LATENCY_MS
            ],
        ),
        (
            f"slower than {defaults.shared.CANARY_MAX_LATENCY_MS} ms",
            [
                g
                for g in timed
                if g["latency_ms"] > defaults.shared.CANARY_MAX_LATENCY_MS
            ],
        ),
    ):
        if off:
            findings.append(
                (
                    f"{len(off)} of {len(timed)} call(s) were {problem}",
                    [describe_generation(generation=g) for g in off],
                )
            )

    return findings


def check_aggregation(records: list[dict]) -> list[Finding]:
    """Find belief states whose aggregation reply was not parsed into sensible claims.

    Warned about, each whenever it happens at all, are belief states without claims,
    and claims that:

    - were named without the samples supporting them, and so were dropped;
    - cited their support in a form that could not be read, and so were counted as
      supported by every sample;
    - cite a sample that is not among the item's stochastic samples;
    - cite the same sample more than once;
    - have a confidence above 1.

    The first two are counted by the parser, under the record's
    "claim_extraction_issues"; a record without that field shows neither. The
    parser keeps a sample cited twice once and counts that there too; a record without
    the field shows the repeat in the claim's indices instead.

    Parameters
    ----------
    records: list[dict]
        Belief state records as belief_state_record() writes them; records without
        "claims" are passed over. Those holding their "samples" also have the samples
        their claims cite checked.

    Returns
    -------
    list[Finding]
        One finding per problem found.
    """
    belief_states = [record for record in records if "claims" in record]
    findings = []

    without_claims = [record for record in belief_states if not record["claims"]]
    if without_claims:
        findings.append(
            (
                f"{len(without_claims)} of {len(belief_states)} belief state(s) "
                f"have no claims",
                [repr(record["query"][:60]) for record in without_claims],
            )
        )

    for issue, problem in (
        (
            "num_claims_without_support",
            "claim(s) named without their supporting samples, and dropped",
        ),
        (
            "num_unparseable_supports",
            "claim(s) whose supporting samples could not be read, and were counted "
            "as supported by every sample",
        ),
        (
            "num_repeated_supports",
            "claim(s) citing the same sample more than once, kept once",
        ),
    ):
        counts = [
            (record, record.get("claim_extraction_issues", {}).get(issue, 0))
            for record in belief_states
        ]
        if total := sum(count for _, count in counts):
            findings.append(
                (
                    f"{total} {problem}",
                    [
                        f"{count} for {record['query'][:60]!r}"
                        for record, count in counts
                        if count
                    ],
                )
            )

    # Per claim, the belief state it belongs to and what is wrong with its support
    off_range, repeated, overconfident = [], [], []
    for record in belief_states:
        stochastic = {
            sample["index"]
            for sample in record.get("samples", [])
            if not sample["is_candidate"]
        }
        for claim in record["claims"]:
            indices = claim["supporting_sample_indices"]
            example = f"{claim['text'][:60]!r} for {record['query'][:60]!r}"
            if stochastic and not set(indices) <= stochastic:
                off_range.append(example)
            if len(indices) != len(set(indices)):
                repeated.append(example)
            if claim["confidence"] > 1:
                overconfident.append(example)
    num_claims = sum(len(record["claims"]) for record in belief_states)
    findings.extend(
        (f"{len(examples)} of {num_claims} claim(s) {problem}", examples)
        for problem, examples in (
            ("cite a sample that is not among their stochastic samples", off_range),
            ("cite the same sample more than once", repeated),
            ("have a confidence above 1", overconfident),
        )
        if examples
    )

    return findings


def check_identical_samples(records: list[dict]) -> list[Finding]:
    """Find stochastic samples that repeat each other.

    Warned about are more than defaults.shared.CANARY_MAX_IDENTICAL_SAMPLE_FRACTION of the
    stochastic samples repeating another sample of their item, and more than
    defaults.shared.CANARY_MAX_ALL_IDENTICAL_ITEM_FRACTION of the items with two or more
    stochastic samples having all of them the same. Either suggests the sampling
    temperature is not applied, and leaves their belief states without signal.

    Parameters
    ----------
    records: list[dict]
        Records holding a "query" and its "samples"; others are passed over.

    Returns
    -------
    list[Finding]
        One finding per problem found.
    """
    # Per item, its query, its stochastic samples and how many of them say what an
    # earlier one of them said
    repeats = []
    for record in records:
        if "samples" not in record:
            continue
        texts = [
            sample["text"].strip()
            for sample in record["samples"]
            if not sample["is_candidate"]
        ]
        repeats.append((record["query"], len(texts), len(texts) - len(set(texts))))
    findings = []

    num_stochastic = sum(num_samples for _, num_samples, _ in repeats)
    num_repeats = sum(num_repeated for _, _, num_repeated in repeats)
    if (
        num_repeats
        > defaults.shared.CANARY_MAX_IDENTICAL_SAMPLE_FRACTION * num_stochastic
    ):
        findings.append(
            (
                f"{num_repeats} of {num_stochastic} stochastic sample(s) repeat "
                f"another sample of their item",
                [
                    f"{num_repeated} of {num_samples} for {query[:60]!r}"
                    for query, num_samples, num_repeated in repeats
                    if num_repeated
                ],
            )
        )

    # All of an item's samples the same: every one but the first repeats another
    several = [repeat for repeat in repeats if repeat[1] >= 2]
    all_identical = [
        (query, num_samples)
        for query, num_samples, num_repeated in several
        if num_repeated == num_samples - 1
    ]
    if len(
        all_identical
    ) > defaults.shared.CANARY_MAX_ALL_IDENTICAL_ITEM_FRACTION * len(several):
        findings.append(
            (
                f"{len(all_identical)} of {len(several)} item(s) have all their "
                f"stochastic samples the same",
                [
                    f"all {num_samples} for {query[:60]!r}"
                    for query, num_samples in all_identical
                ],
            )
        )

    return findings


def check_belief_states(
    records: list[dict], samples_checked: bool = False
) -> list[Finding]:
    """Run every check of this module on a batch of sample or belief state records.

    Parameters
    ----------
    records: list[dict]
        Records with a "query" and its "samples", or belief state records as
        belief_state_record() writes them.
    samples_checked: bool
        Whether the samples were checked already, as they were drawn. Their
        generations and their repeats are then not checked again, while the
        aggregation check still reads them for the samples a claim may cite.

    Returns
    -------
    list[Finding]
        The findings of check_generations(), check_aggregation() and, unless the
        samples were checked already, check_identical_samples(), in that order.
    """
    findings = check_generations(
        generations=collect_generations(
            records=records, with_samples=not samples_checked
        )
    ) + check_aggregation(records=records)
    if not samples_checked:
        findings += check_identical_samples(records=records)

    return findings


def flag_record(record: dict) -> list[dict]:
    """Flag every part of one belief state record that shows a sign of trouble.

    The record is flagged, each wherever it happens at all, for:

    - a sample or the candidate response that is empty, was cut off at its token cap,
      or took less than defaults.shared.CANARY_MIN_LATENCY_MS;
    - two or more stochastic samples that are all the same;
    - no claims, claims the aggregation reply named without support or with support
      that could not be read, and a claim extraction cut off at its token cap;
    - a claim citing a sample that is not among the stochastic samples, citing one
      sample more than once, or with a confidence above 1;
    - an empty summary, or one cut off at its token cap;
    - the reply the summary's claims were read back from cut off at its token cap, no
      claims read back out of the summary, and a claim read back that does not end
      the way a sentence does, which is what an extraction cut off mid-claim leaves.

    Parameters
    ----------
    record: dict
        Belief state record with its "samples", "claims" and "summary", and, once it
        was measured, its "claim_entropy". A sample marks the candidate response with
        "is_candidate".

    Returns
    -------
    list[dict]
        One flag per sign found, each with the "canary" it is, a "message" saying
        what was found, the "part" of the record it concerns, and its "severity".
        The part is "sample" or "claim", with that sample's "index" or that claim's
        position as "index"; "samples", "claims", "summary" or "topics" as a whole; or
        "topic_claim", with that claim's "text". The severity is "error" for a
        problem with the item itself, its samples, candidate response, belief state
        claims or summary, and "warning" for one with measuring its claim entropy, the
        parts in MEASUREMENT_PARTS, and for stochastic samples all the same, which a
        question with one short answer can give a working sampler too.
    """
    flags = []

    def flag(
        canary: str, message: str, part: str, severity: str | None = None, **where
    ) -> None:
        flags.append(
            {
                "canary": canary,
                "message": message,
                "part": part,
                **where,
                "severity": severity
                or ("warning" if part in MEASUREMENT_PARTS else "error"),
            }
        )

    samples = record.get("samples", [])
    for sample in samples:
        # Samples are numbered from 1, as the explorer shows them
        name = (
            "The candidate response"
            if sample["is_candidate"]
            else f"Sample #{sample['index'] + 1}"
        )
        if not sample["text"].strip():
            flag("empty_sample", f"{name} is empty", "sample", index=sample["index"])
        if sample.get("truncated"):
            flag(
                "truncated_sample",
                f"{name} was cut off at its token cap",
                "sample",
                index=sample["index"],
            )
        # A slow call says nothing about its result; only a suspiciously fast one does
        latency_ms = sample.get("latency_ms")
        if (
            latency_ms is not None
            and latency_ms < defaults.shared.CANARY_MIN_LATENCY_MS
        ):
            flag(
                "latency",
                f"{name} took only {latency_ms:.0f} ms",
                "sample",
                index=sample["index"],
            )

    stochastic = [sample for sample in samples if not sample["is_candidate"]]
    if len(stochastic) >= 2 and len({s["text"].strip() for s in stochastic}) == 1:
        flag(
            "identical_samples",
            f"All {len(stochastic)} stochastic samples are the same",
            "samples",
            severity="warning",
        )

    claims = record.get("claims", [])
    if not claims:
        flag("no_claims", "The belief state has no claims", "claims")
    issues = record.get("claim_extraction_issues", {})
    for issue, message in (
        (
            "num_claims_without_support",
            "claim(s) named without their supporting samples were dropped",
        ),
        (
            "num_unparseable_supports",
            "claim(s) whose supporting samples could not be read count as supported "
            "by every sample",
        ),
    ):
        if issues.get(issue):
            flag(issue.removeprefix("num_"), f"{issues[issue]} {message}", "claims")
    if record.get("claim_extraction_truncated"):
        flag(
            "truncated_claim_extraction",
            "The reply the claims were read from was cut off at its token cap",
            "claims",
        )

    # The samples a claim may cite: the stochastic ones
    citable = {sample["index"] for sample in samples if not sample["is_candidate"]}
    for position, claim in enumerate(claims):
        indices = claim["supporting_sample_indices"]
        if citable and not set(indices) <= citable:
            flag(
                "support_out_of_range",
                f"Claim {position + 1} cites a sample it cannot: one that is not a "
                f"stochastic sample",
                "claim",
                index=position,
            )
        if len(indices) != len(set(indices)):
            flag(
                "repeated_support",
                f"Claim {position + 1} cites the same sample more than once",
                "claim",
                index=position,
            )
        if claim["confidence"] > 1:
            flag(
                "overconfident_claim",
                f"Claim {position + 1} has a confidence above 1",
                "claim",
                index=position,
            )

    if not (record.get("summary") or "").strip():
        flag("empty_summary", "The summary is empty", "summary")
    if record.get("summary_truncated"):
        flag("truncated_summary", "The summary was cut off at its token cap", "summary")

    if "claim_entropy" in record:
        if record["claim_entropy"].get("extraction_truncated"):
            flag(
                "truncated_summary_claim_extraction",
                "The reply the summary's claims were read back from was cut off at "
                "its token cap",
                "topics",
            )
        summary_claims = record["claim_entropy"]["claims"]
        if not summary_claims:
            flag(
                "no_summary_claims",
                "No claims were read back out of the summary",
                "topics",
            )
        for text in summary_claims:
            if not text.rstrip().endswith(CLAIM_ENDINGS):
                flag(
                    "cut_off_summary_claim",
                    f"A claim read back out of the summary looks cut off: "
                    f"{text[-40:]!r}",
                    "topic_claim",
                    text=text,
                )

    return flags


def report_sample_block(
    samples_per_item: list[tuple[str, list[Sample]]],
    log: Callable[[str], None] = tqdm.write,
) -> list[str]:
    """Check one block of freshly drawn samples and print a warning per problem.

    Parameters
    ----------
    samples_per_item: list[tuple[str, list[Sample]]]
        Per item of the block, its query and its samples, as get_samples() hands them
        to its on_block hook.
    log: Callable[[str], None]
        Prints a message, as for report_canaries().

    Returns
    -------
    list[str]
        The warnings printed, one per problem found; empty when there is none.
    """
    return report_canaries(
        findings=check_belief_states(
            records=[
                {"query": query, "samples": [sample.model_dump() for sample in samples]}
                for query, samples in samples_per_item
            ]
        ),
        log=log,
    )


def report_canaries(
    findings: list[Finding], log: Callable[[str], None] = tqdm.write
) -> list[str]:
    """Print a warning per finding, with up to defaults.shared.CANARY_NUM_EXAMPLES examples.

    Parameters
    ----------
    findings: list[Finding]
        Problems found, with their examples.
    log: Callable[[str], None]
        Prints a message. tqdm.write by default, so that a progress bar in flight is
        not broken up.

    Returns
    -------
    list[str]
        The warnings printed, one per finding; empty when there is none.
    """
    messages = [
        "\n".join(
            [
                f"WARNING (canary): {problem}. For example:",
                *(
                    f"  - {example}"
                    for example in examples[: defaults.shared.CANARY_NUM_EXAMPLES]
                ),
            ]
        )
        for problem, examples in findings
    ]
    for message in messages:
        log(message)

    return messages
