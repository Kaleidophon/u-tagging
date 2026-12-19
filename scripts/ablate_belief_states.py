"""
Ablations over the belief states of the u-tagging experiments (run_tagging_experiments.py).

A belief state rests on the unique claims the claim extraction model aggregates from the
stochastic samples of an item, each with the indices of the samples supporting it. This
script asks how many samples those claims need.

The claims are read from <items_dir>/<dataset>/<model>/<run_name>/scored/direct.jsonl,
the scored results of the direct baseline, which hold one record per test item with its
"samples", "belief_state_claims" and the "silver_claims" of its candidate response.
belief_states.jsonl is not read: it is an append-only cache that also keeps rows
of earlier runs. A supporting sample index outside the item's samples, which the
extraction model now and then invents, is dropped, and a claim left without one is not
counted.

Now and then the extraction model loops and repeats claims, up to thousands of times for
one item, so claims with the same text, up to case and surrounding whitespace, are
counted as one, with the supporting samples of all of them. Loops that reword the claim
each time are not caught and still inflate the count of the sample they start from.

The samples are taken in their stored order, and a claim's first sample is its lowest
supporting index. For every k from --min-samples to the number of samples:

1. new_claims: the number of claims whose first sample is sample k, the claims no
   earlier sample made, averaged over the items with claims of a dataset and model.
2. coverage: the percentage of the candidate response's silver claims that the first k
   samples make. Jev matches every silver claim to the belief state claims of its item
   (JEV_SEMANTIC_CLUSTER_*): each belief state claim is a group of its own, and each
   silver claim joins the one it asserts the same as, or none. A silver claim is covered
   from the first sample of the belief state claim it joins on; one that joins none, or
   whose item has no belief state claims, is never covered. The percentage is over all
   silver claims of a dataset and model.

3. summary_coverage and weighted_summary_coverage, for every k of --summary-samples
   and all samples: the share of an item's unique claims, those of all its samples,
   that its belief state summary states, averaged over the items with claims, in
   percent; weighted, every claim counts by the share of the samples supporting it.
   The summary from all samples is the run's own; those from the first k samples are
   built as the u-tagging pipeline builds them (aggregate(), then
   summarize_belief_states() in the "tagging" style, with the run's belief state
   models) with --build-summaries, and cached in
   <output_dir>/summaries/<dataset>/<model>/num_samples_<k>.jsonl. Jev decides whether
   a summary states a claim as it decides whether a judge sample supports one
   (JEV_CLAIM_SUPPORT_*, measure_sample_support() in src/tagging/evaluation.py), with
   --measure-summaries, cached in
   <output_dir>/summary_support/<dataset>/<model>/num_samples_<k>.jsonl. A run is
   plotted once every k is checked; what is still missing is counted, with a rough
   cost.

The matching costs one Jev request per silver claim and is only run with --match-claims;
every match is cached in <output_dir>/candidate_matches/<dataset>/<model>.jsonl, by query,
silver claims and a fingerprint of the Jev prompt and model, so a rerun only asks Jev about
items it has not matched yet. Without --match-claims, coverage is computed for the
datasets and models whose items are all cached, and the requests the others would need
are counted.

new_claims and coverage each get one figure per dataset, <output_dir>/<name>_<dataset>.pdf
with name belief_new_claims or belief_claim_coverage, one line per model with a band of
one standard error (over silver claims for coverage, over items for new_claims), and one
with every dataset, <output_dir>/<name>.pdf, one line per dataset, the mean over its
models. The summary metrics at all samples share one grouped bar plot,
<output_dir>/belief_summary_coverage.pdf, one group per dataset and one bar per model:
summary_coverage as the bar and weighted_summary_coverage, at least as large, as a
hatched segment on top, without error bars. The per-k values go to <output_dir>/belief_ablation.json.
"""

# STD
import argparse
import json
import os

# EXT
import matplotlib

# Chosen before pyplot is imported: the script only ever writes files, and a remote box
# has no display for the interactive backends to find
matplotlib.use("Agg")
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
import numpy as np
from tqdm import tqdm

from typesafe_sdk import Choice

# PROJECT
from scripts.ablate_judge_pipeline import MODELS, plot_datasets
from src.belief_state.aggregation import (
    aggregate,
    build_aggregation_prompt,
    summarize_belief_states,
)
from src.belief_state.base import BeliefState, Claim
from src.client import JevClient, LLMClient, get_client
import src.defaults as defaults
from src.belief_state.claim_entropy import cluster_incrementally
from src.tagging.tags import (
    TAG_PATTERN,
)
from src.api_keys import import_secrets
from src.prompts import (
    AGGREGATION_PROMPT,
    JEV_CLAIM_SUPPORT_CRITERIA,
    JEV_CLAIM_SUPPORT_INSTRUCTIONS,
    JEV_SEMANTIC_CLUSTER_CRITERIA,
    JEV_SEMANTIC_CLUSTER_INSTRUCTIONS,
    PROMPT_TEMPLATES,
)
from src.tagging.results import (
    DATASETS,
    LABEL_FONT_SIZE,
    LEGEND_FONT_SIZE,
    MODEL_NAMES,
    TICK_FONT_SIZE,
)
from src.jsonl import fingerprint, read_jsonl, write_jsonl

# Per metric: the name its figures are written under, its y label, the y value of a
# dashed reference line, or None for none, and its kind of plot: "line", against the
# number of samples (plot_datasets()), "bar", at all samples (plot_grouped_bars()), or
# "on_top", stacked onto the bars of the "bar" metric in the same figure
METRICS = {
    "new_claims": ("belief_new_claims", "New claims per sample", None, "line"),
    "coverage": ("belief_claim_coverage", "Claims covered (%)", None, "line"),
    "summary_coverage": (
        "belief_summary_coverage",
        "Claim Coverage (%)",
        None,
        "bar",
    ),
    "weighted_summary_coverage": (
        "belief_weighted_summary_coverage",
        "Weighted Claim Coverage (%)",
        None,
        "on_top",
    ),
}
# Summary style of the u-tagging pipeline, whose summaries the summary metrics measure
SUMMARY_STYLE = "tagging"
# Items whose summary claims Jev checks together before their decisions are cached
SUPPORT_CHUNK_SIZE = 50
# Longest summary put to Jev, in characters, over twice the longest of the u-tagging runs
# but one: that one loops on a phrase for 750,000 characters, beyond what Jev takes in a
# request. An item with a longer summary is left out of the summary metrics
MAX_SUMMARY_CHARACTERS = 20_000
# Most questions sent with one Jev request; assumed to be the same limit as Jev's
# MAX_JEV_CRITERIA criteria per question
MAX_JEV_QUESTIONS = 255
# Prices in dollars per million tokens, (input, output), for the cost estimate; a model
# without a price has its tokens reported alone. The Batch API halves the LLM prices
PRICES_PER_MILLION = {
    "claude-haiku-5-5": (0.10, 0.50),
    "gpt-5.4-mini": (0.75, 4.50),
    "jev": (0.042, 0.0),
}
# How a summary is checked for a claim, as measure_sample_support() in src/tagging/evaluation.py
# checks a judge sample; a cached decision made another way is not reused
SUPPORT_FINGERPRINT = fingerprint(
    JEV_CLAIM_SUPPORT_INSTRUCTIONS,
    json.dumps(JEV_CLAIM_SUPPORT_CRITERIA, sort_keys=True),
    defaults.shared.JEV_MODEL_IDENTIFIER,
    str(defaults.u_tagging.JEV_SUPPORT_CONFIDENCE_THRESHOLD),
)
# Items whose silver claims are matched together before their matches are cached, so
# that an interrupted run loses at most this many items' requests
MATCH_CHUNK_SIZE = 25
# Most criteria Jev takes in one choice question
MAX_JEV_CRITERIA = 255
# How the silver claims are matched to the belief state claims; a cached match made
# another way is not reused
MATCH_FINGERPRINT = fingerprint(
    JEV_SEMANTIC_CLUSTER_INSTRUCTIONS,
    json.dumps(JEV_SEMANTIC_CLUSTER_CRITERIA, sort_keys=True),
    defaults.shared.JEV_MODEL_IDENTIFIER,
)


def first_samples(record: dict, num_samples: int) -> dict[str, tuple[str, int]]:
    """The belief state claims of a record, each with its first supporting sample.

    Parameters
    ----------
    record: dict
        Record of scored/direct.jsonl, with its "belief_state_claims" and their
        "supporting_sample_indices".
    num_samples: int
        Number of samples of the record; supporting indices outside them are dropped.

    Returns
    -------
    dict[str, tuple[str, int]]
        By claim text, lowercased and stripped, the text of its first claim of that text
        and the lowest index of a sample supporting any of them. Claims without a
        supporting index inside the samples are left out.
    """
    claims = {}
    for claim in record["belief_state_claims"] or []:
        indices = [
            index
            for index in claim["supporting_sample_indices"]
            if 0 <= index < num_samples
        ]
        if indices:
            key = claim["text"].strip().lower()
            text, first = claims.get(key, (claim["text"], num_samples))
            claims[key] = (text, min(first, *indices))

    return claims


def belief_shards(record: dict, num_samples: int) -> list[list[str]]:
    """Split a record's belief state claims into shards Jev can choose among at once.

    A silver claim is placed among one shard's claims, each a group, with one criterion
    per group and one for none of them; the silver claims placed before it may have
    opened groups of their own. A shard is therefore at most MAX_JEV_CRITERIA - 1 minus
    the number of silver claims long, and at least one claim.

    Parameters
    ----------
    record: dict
        Record of scored/direct.jsonl, with its "silver_claims" and
        "belief_state_claims".
    num_samples: int
        Number of samples of the record.

    Returns
    -------
    list[list[str]]
        The texts of the belief state claims, as first_samples() gives them, in shards
        of consecutive claims; a single shard for all but the largest belief states.
    """
    texts = [
        text
        for text, _ in first_samples(record=record, num_samples=num_samples).values()
    ]
    size = max(1, MAX_JEV_CRITERIA - 1 - len(record["silver_claims"]))

    return [texts[start : start + size] for start in range(0, len(texts), size)]


def match_candidate_claims(
    records: list[dict],
    num_samples: int,
    cache_path: str,
    jev_client: JevClient | None,
    progress: tqdm | None = None,
) -> tuple[dict[str, list[str | None]], int]:
    """Match every silver claim of the candidate responses to a belief state claim.

    Every item's belief state claims are given to cluster_incrementally() as groups of
    one claim each, and its silver claims are placed among them one by one: a silver
    claim matches the belief state claim of the group it joins, or none when it opens a
    group of its own or joins one a silver claim opened. A belief state too large for one
    Jev question is split by belief_shards() and its silver claims are placed among each
    shard's claims in turn; a silver claim matching in several shards matches the belief
    state claim with the earliest first sample. Items without belief state
    claims or without silver claims match nothing and take no request. Matches are read
    from the cache, and the new ones appended to it every MATCH_CHUNK_SIZE items.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl, with their "prompt", "silver_claims" and
        "belief_state_claims".
    num_samples: int
        Number of samples per record.
    cache_path: str
        JSONL caching the matches, one row per item.
    jev_client: JevClient | None
        Client of TypeSafe's decision API; None asks Jev nothing and leaves the items
        not cached unmatched.
    progress: tqdm | None
        Progress bar over Jev requests, advanced by every chunk of items matched.

    Returns
    -------
    tuple[dict[str, list[str | None]], int]
        By query, per silver claim in order, the text of the belief state claim it
        matches or None; items neither cached nor matched are missing. Also the number
        of Jev requests the missing items would take.
    """
    cached = {
        row["query"]: row["matches"]
        for row in (read_jsonl(cache_path) if os.path.exists(cache_path) else [])
        if row["fingerprint"] == MATCH_FINGERPRINT
    }
    matches, pending = {}, []
    for record in records:
        silver_texts = [claim["text"] for claim in record["silver_claims"]]
        cached_matches = cached.get(record["prompt"])
        if (
            cached_matches is not None
            and [match["claim"] for match in cached_matches] == silver_texts
        ):
            matches[record["prompt"]] = [
                match["belief_claim"] for match in cached_matches
            ]
        elif not silver_texts or not first_samples(
            record=record, num_samples=num_samples
        ):
            matches[record["prompt"]] = [None] * len(silver_texts)
        else:
            pending.append(record)

    num_requests = sum(
        len(record["silver_claims"])
        * len(belief_shards(record=record, num_samples=num_samples))
        for record in pending
    )
    if not pending or jev_client is None:
        return matches, num_requests

    for start in range(0, len(pending), MATCH_CHUNK_SIZE):
        chunk = pending[start : start + MATCH_CHUNK_SIZE]
        # Every shard of every item of the chunk, by the position of its item
        shards = [
            (position, shard)
            for position, record in enumerate(chunk)
            for shard in belief_shards(record=record, num_samples=num_samples)
        ]
        clusters = cluster_incrementally(
            claim_lists=[
                [claim["text"] for claim in chunk[position]["silver_claims"]]
                for position, _ in shards
            ],
            queries=[chunk[position]["prompt"] for position, _ in shards],
            instructions=JEV_SEMANTIC_CLUSTER_INSTRUCTIONS,
            criteria=JEV_SEMANTIC_CLUSTER_CRITERIA,
            jev_client=jev_client,
            model_identifier=defaults.shared.JEV_MODEL_IDENTIFIER,
            desc="Matching chunk",
            initial_clusters=[[[text] for text in shard] for _, shard in shards],
            leave=False,
        )

        # Per item, per silver claim text, the belief state claims it joined in any shard
        joined = [{} for _ in chunk]
        for (position, shard), groups in zip(shards, clusters):
            # A belief state group holds its belief state claim first and then the
            # silver claims that joined it
            for group in groups[: len(shard)]:
                for silver_text in group[1:]:
                    joined[position].setdefault(silver_text, []).append(group[0])

        rows = []
        for record, record_joined in zip(chunk, joined):
            claims = first_samples(record=record, num_samples=num_samples)
            record_matches = [
                min(
                    record_joined[claim["text"]],
                    key=lambda text: claims[text.strip().lower()][1],
                )
                if claim["text"] in record_joined
                else None
                for claim in record["silver_claims"]
            ]
            matches[record["prompt"]] = record_matches
            rows.append(
                {
                    "query": record["prompt"],
                    "fingerprint": MATCH_FINGERPRINT,
                    "matches": [
                        {"claim": claim["text"], "belief_claim": match}
                        for claim, match in zip(record["silver_claims"], record_matches)
                    ],
                }
            )
        write_jsonl(path=cache_path, rows=rows, mode="a")
        if progress is not None:
            progress.update(
                sum(len(chunk[position]["silver_claims"]) for position, _ in shards)
            )

    return matches, 0


def belief_state_models(records: list[dict]) -> tuple[str, str, str]:
    """The provider and models that built a run's belief states.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl of one run, with their
        "extraction_model_identifier" and "summary_model_identifier".

    Returns
    -------
    tuple[str, str, str]
        The provider, "anthropic" for a Claude model and defaults.shared.BELIEF_STATE_PROVIDER
        otherwise, as run_tagging_experiments.py defaults it, then the claim extraction
        and the summary model.
    """
    extraction_model = records[0]["extraction_model_identifier"]
    summary_model = records[0]["summary_model_identifier"]
    provider = (
        "anthropic"
        if extraction_model.startswith("claude")
        else defaults.shared.BELIEF_STATE_PROVIDER
    )

    return provider, extraction_model, summary_model


def summary_fingerprint(extraction_model: str, summary_model: str) -> str:
    """How a summary from k samples is built, as get_belief_states() in
    run_tagging_experiments.py builds one; a cached summary built another way is not
    reused.

    Parameters
    ----------
    extraction_model: str
        Model aggregating the samples into claims.
    summary_model: str
        Model writing the summary.

    Returns
    -------
    str
        Fingerprint of the aggregation and summary prompts, token caps and models,
        and of the models' system prompts in
        defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS; a model without one adds nothing.
    """
    system_prompts = [
        defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS[model]
        for model in (extraction_model, summary_model)
        if model in defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS
    ]
    return fingerprint(
        AGGREGATION_PROMPT,
        str(defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS),
        PROMPT_TEMPLATES[SUMMARY_STYLE],
        str(defaults.u_tagging.SUMMARY_MAX_TOKENS),
        str(defaults.shared.SUMMARY_MAX_LEFT_OUT_SUPPORT),
        extraction_model,
        summary_model,
        *system_prompts,
    )


def build_summaries(
    records: list[dict],
    num_samples: int,
    cache_path: str,
    client: LLMClient | None,
    batch_size: int,
    progress: tqdm | None = None,
) -> tuple[dict[str, str], int]:
    """Belief state summaries of each item from its first k samples, cached.

    The first num_samples samples of a record, in their stored order, are aggregated into
    claims by aggregate() and summarized by summarize_belief_states() in SUMMARY_STYLE,
    with the run's own models (belief_state_models()), as the u-tagging pipeline builds
    its belief states. Summaries are appended to the cache after every block of items:
    batch_size items, or defaults.shared.BATCH_API_BATCH_SIZE with a client on a Batch API.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl of one run, with their "prompt" and "samples".
    num_samples: int
        Number of samples k each summary is built from.
    cache_path: str
        JSONL caching the summaries, one row per item.
    client: LLMClient | None
        Client serving the run's belief state models; None builds nothing and leaves
        the items not cached without a summary.
    batch_size: int
        Prompts dispatched per call.
    progress: tqdm | None
        Progress bar over LLM calls, two per item built.

    Returns
    -------
    tuple[dict[str, str], int]
        By query, the summary built from its first num_samples samples; items neither
        cached nor built are missing. Also the number of items missing.
    """
    _, extraction_model, summary_model = belief_state_models(records=records)
    summary_print = summary_fingerprint(
        extraction_model=extraction_model, summary_model=summary_model
    )
    summaries = {
        row["query"]: row["summary"]
        for row in (read_jsonl(cache_path) if os.path.exists(cache_path) else [])
        if row["fingerprint"] == summary_print
    }
    pending = [record for record in records if record["prompt"] not in summaries]
    if not pending or client is None:
        return summaries, len(pending)

    block_size = (
        defaults.shared.BATCH_API_BATCH_SIZE if client.use_batch_api else batch_size
    )
    for start in range(0, len(pending), block_size):
        block = pending[start : start + block_size]
        belief_states = aggregate(
            queries=[record["prompt"] for record in block],
            samples_per_item=[
                BeliefState.from_record(
                    record={
                        "query": record["prompt"],
                        "samples": record["samples"][:num_samples],
                    }
                ).samples
                for record in block
            ],
            model_identifier=extraction_model,
            client=client,
            batch_size=batch_size,
            progress=progress,
        )
        summarize_belief_states(
            belief_states=belief_states,
            style=SUMMARY_STYLE,
            client=client,
            model_identifier=summary_model,
            max_tokens=defaults.u_tagging.SUMMARY_MAX_TOKENS,
            batch_size=batch_size,
            progress=progress,
        )
        rows = [
            {
                "query": record["prompt"],
                "num_samples": num_samples,
                "fingerprint": summary_print,
                "summary": belief_state.summary,
                "claims": [claim.model_dump() for claim in belief_state.claims],
            }
            for record, belief_state in zip(block, belief_states)
        ]
        write_jsonl(path=cache_path, rows=rows, mode="a")
        summaries.update((row["query"], row["summary"]) for row in rows)

    return summaries, 0


def reference_claims(record: dict, num_samples: int) -> list[tuple[str, float]]:
    """The unique claims of all of a record's samples, each with its support.

    Parameters
    ----------
    record: dict
        Record of scored/direct.jsonl, with its "belief_state_claims".
    num_samples: int
        Number of samples of the record.

    Returns
    -------
    list[tuple[str, float]]
        Per unique claim, as first_samples() gives them, its text and the share of the
        samples supporting it, claims of the same text pooling their samples.
    """
    supporting = {}
    for claim in record["belief_state_claims"] or []:
        key = claim["text"].strip().lower()
        supporting.setdefault(key, set()).update(
            index
            for index in claim["supporting_sample_indices"]
            if 0 <= index < num_samples
        )

    return [
        (text, len(supporting[key]) / num_samples)
        for key, (text, _) in first_samples(
            record=record, num_samples=num_samples
        ).items()
    ]


def support_questions(claims: list[str]) -> list[dict[str, Choice]]:
    """Jev's questions whether a text supports each claim, in requests it takes.

    Parameters
    ----------
    claims: list[str]
        Claims to ask about, in order.

    Returns
    -------
    list[dict[str, Choice]]
        One mapping of questions per request, each at most MAX_JEV_QUESTIONS long, keyed
        "statement_<index>" by the claim's index in claims, as measure_sample_support()
        asks them.
    """
    questions = {
        f"statement_{index}": Choice(
            instructions=JEV_CLAIM_SUPPORT_INSTRUCTIONS.format(text=text),
            criteria=JEV_CLAIM_SUPPORT_CRITERIA,
        )
        for index, text in enumerate(claims)
    }
    keys = list(questions)

    return [
        {key: questions[key] for key in keys[start : start + MAX_JEV_QUESTIONS]}
        for start in range(0, len(keys), MAX_JEV_QUESTIONS)
    ]


def measure_summary_support(
    records: list[dict],
    summaries: dict[str, str],
    num_samples: int,
    cache_path: str,
    jev_client: JevClient | None,
    progress: tqdm | None = None,
) -> tuple[dict[str, list[bool]], int]:
    """Whether each item's summary supports each unique claim of its samples, cached.

    The summary is put to Jev as measure_sample_support() in src/tagging/evaluation.py puts a
    judge sample: its state holds the query and the summary without tags, and every
    claim is one question (JEV_CLAIM_SUPPORT_*). The summary supports a claim when Jev
    answers "yes" with a confidence above defaults.u_tagging.JEV_SUPPORT_CONFIDENCE_THRESHOLD.
    Unlike there, the requests of many items go out together, and an item with more
    than MAX_JEV_QUESTIONS claims takes several requests. Decisions are appended to the
    cache every SUPPORT_CHUNK_SIZE items. Items without claims or with a summary longer
    than MAX_SUMMARY_CHARACTERS are left out, the latter counted in a message, and an
    empty summary supports no claim without a request.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl of one run, with their "prompt" and
        "belief_state_claims".
    summaries: dict[str, str]
        By query, the summary to check.
    num_samples: int
        Number of samples of the records, which the claims are drawn from.
    cache_path: str
        JSONL caching the decisions, one row per item.
    jev_client: JevClient | None
        Client of TypeSafe's decision API; None asks Jev nothing.
    progress: tqdm | None
        Progress bar over Jev requests.

    Returns
    -------
    tuple[dict[str, list[bool]], int]
        By query, per claim of reference_claims(), whether the summary supports it;
        items neither cached nor checked are missing. Also the number of Jev requests
        the missing items would take.
    """
    cached = {
        row["query"]: row
        for row in (read_jsonl(cache_path) if os.path.exists(cache_path) else [])
        if row["fingerprint"] == SUPPORT_FINGERPRINT
    }
    decisions, pending = {}, []
    num_too_long = 0
    for record in records:
        claims = [
            text for text, _ in reference_claims(record=record, num_samples=num_samples)
        ]
        summary = summaries[record["prompt"]]
        row = cached.get(record["prompt"])
        if not claims:
            continue
        if summary is not None and len(summary) > MAX_SUMMARY_CHARACTERS:
            num_too_long += 1
            continue
        if (
            row is not None
            and row["claims"] == claims
            and row["summary_fingerprint"] == fingerprint(summary)
        ):
            decisions[record["prompt"]] = row["supported"]
        elif not summary or not summary.strip():
            decisions[record["prompt"]] = [False] * len(claims)
        else:
            pending.append((record, claims, summary))

    if num_too_long and jev_client is not None:
        print(
            f"Leaving out {num_too_long} item(s) whose summary is longer than "
            f"{MAX_SUMMARY_CHARACTERS} characters."
        )
    num_requests = sum(
        len(support_questions(claims=claims)) for _, claims, _ in pending
    )
    if not pending or jev_client is None:
        return decisions, num_requests

    for start in range(0, len(pending), SUPPORT_CHUNK_SIZE):
        chunk = pending[start : start + SUPPORT_CHUNK_SIZE]
        # One request per question shard of every item of the chunk
        requests = [
            (position, questions)
            for position, (_, claims, _) in enumerate(chunk)
            for questions in support_questions(claims=claims)
        ]
        results = jev_client.decide_batch(
            states=[
                {
                    "query": chunk[position][0]["prompt"],
                    "sample": TAG_PATTERN.sub("", chunk[position][2]).strip(),
                }
                for position, _ in requests
            ],
            questions=[questions for _, questions in requests],
            model_identifier=defaults.shared.JEV_MODEL_IDENTIFIER,
        )
        supported = [[False] * len(claims) for _, claims, _ in chunk]
        for (position, questions), result in zip(requests, results):
            for key in questions:
                answer = result.response.choices[key]
                supported[position][int(key.removeprefix("statement_"))] = (
                    answer.choice == "yes"
                    and answer.confidence
                    > defaults.u_tagging.JEV_SUPPORT_CONFIDENCE_THRESHOLD
                )

        rows = [
            {
                "query": record["prompt"],
                "fingerprint": SUPPORT_FINGERPRINT,
                "summary_fingerprint": fingerprint(summary),
                "claims": claims,
                "supported": item_supported,
            }
            for (record, claims, summary), item_supported in zip(chunk, supported)
        ]
        write_jsonl(path=cache_path, rows=rows, mode="a")
        decisions.update((row["query"], row["supported"]) for row in rows)
        if progress is not None:
            progress.update(len(requests))

    return decisions, 0


def summary_metrics(
    records: list[dict], decisions: dict[str, list[bool]], num_samples: int
) -> dict[str, np.ndarray]:
    """The share of each item's unique claims its summary states, plain and weighted.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl of one run.
    decisions: dict[str, list[bool]]
        By query, per claim of reference_claims(), whether the summary supports it, as
        measure_summary_support() gives them.
    num_samples: int
        Number of samples of the records.

    Returns
    -------
    dict[str, np.ndarray]
        One value per item with claims, in percent: "summary_coverage", the share of its
        claims the summary supports, and "weighted_summary_coverage", the same with
        every claim weighted by the share of the samples supporting it.
    """
    coverage, weighted = [], []
    for record in records:
        if record["prompt"] not in decisions:
            continue
        supported = np.array(decisions[record["prompt"]], dtype=float)
        weights = np.array(
            [
                support
                for _, support in reference_claims(
                    record=record, num_samples=num_samples
                )
            ]
        )
        coverage.append(100.0 * supported.mean())
        weighted.append(100.0 * (weights * supported).sum() / weights.sum())

    return {
        "summary_coverage": np.array(coverage),
        "weighted_summary_coverage": np.array(weighted),
    }


def estimate_summary_tokens(
    records: list[dict], num_samples: int, num_all_samples: int
) -> dict[str, float]:
    """Rough token counts of building and checking the summaries from k samples.

    Tokens are characters / 4. The aggregation prompt is built exactly; its reply and the
    summary from k samples are not known yet, so they are taken to hold the unique claims
    of all samples made by one of the first k, with their support among those k, and the
    summary is taken to be as long as that from all samples. Reasoning tokens of the
    belief state models are not counted.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl of one run.
    num_samples: int
        Number of samples k the summaries are built from.
    num_all_samples: int
        Number of samples of the records.

    Returns
    -------
    dict[str, float]
        "llm_input" and "llm_output" tokens of the aggregation and summary calls, and
        "jev_input" tokens of the support requests, over all records.
    """
    tokens = {"llm_input": 0.0, "llm_output": 0.0, "jev_input": 0.0}
    for record in records:
        samples = BeliefState.from_record(
            record={
                "query": record["prompt"],
                "samples": record["samples"][:num_samples],
            }
        ).samples
        # The unique claims of all samples, with their supporting samples among the first k
        supporting = {}
        for claim in record["belief_state_claims"] or []:
            supporting.setdefault(
                claim["text"].strip().lower(), [claim["text"], set()]
            )[1].update(
                index
                for index in claim["supporting_sample_indices"]
                if 0 <= index < num_samples
            )
        claims = [
            Claim(
                text=text,
                confidence=len(indices) / num_samples,
                supporting_sample_indices=sorted(indices),
            )
            for text, indices in supporting.values()
            if indices
        ]
        belief_state = BeliefState(
            query=record["prompt"], samples=samples, claims=claims
        )
        claims_characters = sum(len(claim.text) + 40 for claim in claims)
        summary_characters = len(record["summary"] or "")
        tokens["llm_input"] += (
            len(build_aggregation_prompt(query=record["prompt"], stochastic=samples))
            + len(belief_state.build_summary_prompt(style=SUMMARY_STYLE))
        ) / 4
        tokens["llm_output"] += (claims_characters + summary_characters) / 4
        reference = reference_claims(record=record, num_samples=num_all_samples)
        tokens["jev_input"] += (
            len(record["prompt"])
            + summary_characters
            + sum(
                len(JEV_CLAIM_SUPPORT_INSTRUCTIONS.format(text=text))
                + sum(
                    len(criterion) for criterion in JEV_CLAIM_SUPPORT_CRITERIA.values()
                )
                for text, _ in reference
            )
        ) / 4

    return tokens


def claim_metrics(
    records: list[dict],
    num_samples: int,
    min_samples: int,
    matches: dict[str, list[str | None]] | None,
) -> dict[str, np.ndarray]:
    """The new claims each sample adds and the coverage of the silver claims.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl, with their "prompt", "belief_state_claims" and
        "silver_claims".
    num_samples: int
        Number of samples per record.
    min_samples: int
        Smallest sample k evaluated, counting from 1.
    matches: dict[str, list[str | None]] | None
        By query, per silver claim, the belief state claim it matches, as
        match_candidate_claims() gives them; None leaves coverage out.

    Returns
    -------
    dict[str, np.ndarray]
        Arrays with one column per k from min_samples upward: "new_claims", one row per
        item with belief state claims, holds the number of claims whose first sample is
        sample k; "coverage", one row per silver claim, holds 100 where the first k
        samples make the claim and 0 otherwise.
    """
    new_claims, coverage = [], []
    for record in records:
        claims = first_samples(record=record, num_samples=num_samples)
        if claims:
            counts = np.zeros(num_samples)
            for _, first in claims.values():
                counts[first] += 1
            new_claims.append(counts)
        if matches is None:
            continue
        for match in matches[record["prompt"]]:
            first = (
                claims[match.strip().lower()][1] if match is not None else num_samples
            )
            # The first k samples are samples 0..k-1
            coverage.append(100.0 * (np.arange(1, num_samples + 1) > first))

    metrics = {"new_claims": np.array(new_claims)[:, min_samples - 1 :]}
    if matches is not None:
        metrics["coverage"] = np.array(coverage)[:, min_samples - 1 :]

    return metrics


def summarize_runs(
    runs: dict[tuple[str, str], list[dict]],
    jev_client: JevClient | None,
    secrets: dict[str, str],
    args: argparse.Namespace,
    metric_summaries: dict[str, dict],
) -> None:
    """Build the summaries from k samples, check them with Jev, and add their metrics.

    For every run and every k of --summary-samples, the summaries are built with
    --build-summaries and read from the cache otherwise; the summary from all samples is
    the run's own. With --measure-summaries, Jev checks which unique claims of all samples
    each summary states, otherwise only cached decisions are used. A run gets the summary
    metrics once every k is checked. What remains to be built and checked is counted and
    its cost estimated.

    Parameters
    ----------
    runs: dict[tuple[str, str], list[dict]]
        By dataset and model, the records of scored/direct.jsonl.
    jev_client: JevClient | None
        Client of TypeSafe's decision API, used with --measure-summaries.
    secrets: dict[str, str]
        API keys, those of the belief state providers used with --build-summaries.
    args: argparse.Namespace
        Arguments from parse_args().
    metric_summaries: dict[str, dict]
        Per metric, per dataset, per model, its values, as main() builds them; the
        summary metrics are added in place.

    Returns
    -------
    None
    """
    summary_counts = sorted({*args.summary_samples, args.num_samples})
    paths = {
        (dataset, model, num_samples, kind): os.path.join(
            args.output_dir, kind, dataset, model, f"num_samples_{num_samples}.jsonl"
        )
        for dataset, model in runs
        for num_samples in summary_counts
        for kind in ("summaries", "summary_support")
    }

    # The summaries still to build, for the progress bar over their calls
    num_missing_summaries = {
        (dataset, model, num_samples): build_summaries(
            records=records,
            num_samples=num_samples,
            cache_path=paths[dataset, model, num_samples, "summaries"],
            client=None,
            batch_size=args.batch_size,
        )[1]
        for (dataset, model), records in runs.items()
        for num_samples in args.summary_samples
    }
    progress = (
        tqdm(
            total=2 * sum(num_missing_summaries.values()),
            desc="Building summaries",
            unit="call",
        )
        if args.build_summaries and any(num_missing_summaries.values())
        else None
    )
    clients = {}
    summary_texts = {}
    for (dataset, model), records in runs.items():
        summary_texts[dataset, model, args.num_samples] = {
            record["prompt"]: record["summary"] for record in records
        }
        for num_samples in args.summary_samples:
            client = None
            if (
                args.build_summaries
                and num_missing_summaries[dataset, model, num_samples]
            ):
                provider = belief_state_models(records=records)[0]
                if provider not in clients:
                    clients[provider] = get_client(
                        provider=provider,
                        api_key=secrets[f"{provider.upper()}_API_KEY"],
                        use_batch_api=args.use_batch_api,
                    )
                client = clients[provider]
            texts, num_missing = build_summaries(
                records=records,
                num_samples=num_samples,
                cache_path=paths[dataset, model, num_samples, "summaries"],
                client=client,
                batch_size=args.batch_size,
                progress=progress,
            )
            num_missing_summaries[dataset, model, num_samples] = num_missing
            if not num_missing:
                summary_texts[dataset, model, num_samples] = texts
    if progress is not None:
        progress.close()

    # The Jev requests still to send for the summaries there are, for the progress bar
    num_missing_requests = {
        key: measure_summary_support(
            records=runs[key[:2]],
            summaries=texts,
            num_samples=args.num_samples,
            cache_path=paths[(*key, "summary_support")],
            jev_client=None,
        )[1]
        for key, texts in summary_texts.items()
    }
    progress = (
        tqdm(
            total=sum(num_missing_requests.values()),
            desc="Checking summaries",
            unit="request",
        )
        if args.measure_summaries and any(num_missing_requests.values())
        else None
    )
    values = {}
    for key, texts in summary_texts.items():
        decisions, num_missing = measure_summary_support(
            records=runs[key[:2]],
            summaries=texts,
            num_samples=args.num_samples,
            cache_path=paths[(*key, "summary_support")],
            jev_client=jev_client if args.measure_summaries else None,
            progress=progress,
        )
        num_missing_requests[key] = num_missing
        if not num_missing:
            values[key] = summary_metrics(
                records=runs[key[:2]], decisions=decisions, num_samples=args.num_samples
            )
    if progress is not None:
        progress.close()

    for dataset, model in runs:
        if not all((dataset, model, k) in values for k in summary_counts):
            continue
        for metric in ("summary_coverage", "weighted_summary_coverage"):
            per_k = [values[dataset, model, k][metric] for k in summary_counts]
            metric_summaries[metric].setdefault(dataset, {})[model] = {
                "num_samples": summary_counts,
                "num_rows": len(per_k[-1]),
                metric: [float(item.mean()) for item in per_k],
                f"{metric}_sem": [
                    float(item.std(ddof=1) / np.sqrt(len(item))) for item in per_k
                ],
            }
        print(
            f"{dataset} / {model}: summary coverage at k = "
            + ", ".join(
                f"{k}: {values[dataset, model, k]['summary_coverage'].mean():.1f}% "
                f"({values[dataset, model, k]['weighted_summary_coverage'].mean():.1f}% "
                "weighted)"
                for k in summary_counts
            )
        )

    # The cost of what is still missing: summaries not built, and summaries not checked,
    # whether or not they are built yet
    num_calls, num_requests = 0, 0
    tokens = {}
    for (dataset, model), records in runs.items():
        _, extraction_model, _ = belief_state_models(records=records)
        for num_samples in summary_counts:
            missing_summary = num_missing_summaries.get(
                (dataset, model, num_samples), 0
            )
            key = (dataset, model, num_samples)
            missing_check = key not in values and (
                key in num_missing_requests or missing_summary
            )
            if not missing_summary and not missing_check:
                continue
            estimate = estimate_summary_tokens(
                records=records,
                num_samples=num_samples,
                num_all_samples=args.num_samples,
            )
            if missing_summary:
                share = missing_summary / len(records)
                num_calls += 2 * missing_summary
                model_tokens = tokens.setdefault(extraction_model, [0.0, 0.0])
                model_tokens[0] += share * estimate["llm_input"]
                model_tokens[1] += share * estimate["llm_output"]
            if missing_check:
                requests = num_missing_requests.get(key) or sum(
                    len(
                        support_questions(
                            claims=[
                                text
                                for text, _ in reference_claims(
                                    record=record, num_samples=args.num_samples
                                )
                            ]
                        )
                    )
                    for record in records
                )
                num_requests += requests
                jev_tokens = tokens.setdefault("jev", [0.0, 0.0])
                jev_tokens[0] += estimate["jev_input"]
    if num_calls or num_requests:
        print(
            f"Still missing: {num_calls} LLM call(s) to build summaries and "
            f"{num_requests} Jev request(s) to check them. Rough cost (characters / 4, "
            "no reasoning tokens"
            + (", Batch API prices" if args.use_batch_api else "")
            + "):"
        )
        for name, (input_tokens, output_tokens) in tokens.items():
            price = PRICES_PER_MILLION.get(name)
            discount = 0.5 if args.use_batch_api and name != "jev" else 1.0
            cost = (
                f"~${discount * (input_tokens * price[0] + output_tokens * price[1]) / 1e6:.2f}"
                if price is not None
                else "no price known"
            )
            print(
                f"  {name}: {input_tokens / 1e6:.1f}M input, "
                f"{output_tokens / 1e6:.1f}M output tokens, {cost}"
            )


def plot_grouped_bars(
    summary: dict[str, dict[str, dict]],
    metric: str,
    ylabel: str,
    path: str,
    top_summary: dict[str, dict[str, dict]] | None = None,
    top_metric: str | None = None,
    top_label: str | None = None,
) -> None:
    """Plot a metric at all samples as bars, one group per dataset and one bar per model.

    Each bar is the metric's value at the largest number of samples. With a
    ``top_metric``, which is at least as large, a hatched, lighter segment on top of each
    bar reaches up to its value; a top value below the bar's is drawn as no segment and
    reported. Standard errors are left out of the plot; they stay in
    belief_ablation.json.

    Parameters
    ----------
    summary: dict[str, dict[str, dict]]
        Per dataset, per model, the metric's values under its name, one per number of
        samples, as main() builds them.
    metric: str
        Metric plotted.
    ylabel: str
        Label of the y-axis.
    path: str
        PDF file the figure is written to.
    top_summary: dict[str, dict[str, dict]] | None
        The values of the metric on top, as ``summary`` holds those of ``metric``; None
        draws bars alone.
    top_metric: str | None
        Metric drawn on top.
    top_label: str | None
        Legend label of the segments on top.

    Returns
    -------
    None
    """
    datasets = list(summary)
    models = list(
        dict.fromkeys(model for results in summary.values() for model in results)
    )
    width = 0.8 / len(models)
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]

    def values_of(
        results: dict[str, dict[str, dict]], model: str, key: str
    ) -> np.ndarray:
        # Per dataset, the model's value under key at the largest number of samples
        return np.array(
            [
                results[dataset][model][key][-1]
                if model in results.get(dataset, {})
                else np.nan
                for dataset in datasets
            ]
        )

    figure, axes = plt.subplots(figsize=(7.8, 5.6))
    for position, (model, color) in enumerate(zip(models, colors)):
        offsets = np.arange(len(datasets)) + (position - (len(models) - 1) / 2) * width
        values = values_of(results=summary, model=model, key=metric)
        axes.bar(
            offsets,
            values,
            width=width,
            color=color,
            alpha=0.6,
            label=MODEL_NAMES.get(model, model),
        )
        if top_summary is None:
            continue
        top_values = values_of(results=top_summary, model=model, key=top_metric)
        if np.any(top_values < values):
            print(
                f"{top_metric} is below {metric} for {model} on some dataset; "
                "its segment is left out there."
            )
        axes.bar(
            offsets,
            np.clip(top_values - values, 0, None),
            bottom=values,
            width=width,
            color=color,
            alpha=0.25,
            hatch="///",
            edgecolor="white",
            linewidth=0,
        )

    axes.set_xticks(
        np.arange(len(datasets)),
        labels=[DATASETS.get(dataset, dataset) for dataset in datasets],
    )
    axes.set_ylabel(ylabel, fontsize=LABEL_FONT_SIZE)
    axes.tick_params(labelsize=TICK_FONT_SIZE)
    axes.set_ylim(0, 100)
    axes.grid(axis="y", alpha=0.3)
    axes.set_axisbelow(True)
    axes.spines[["top", "right"]].set_visible(False)
    handles, labels = axes.get_legend_handles_labels()
    if top_summary is not None:
        handles.append(
            Patch(
                facecolor="0.6", alpha=0.35, hatch="///", edgecolor="white", linewidth=0
            )
        )
        labels.append(top_label)
    axes.legend(
        handles,
        labels,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=2,
        frameon=False,
        fontsize=LEGEND_FONT_SIZE,
    )
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)
    print(f"Wrote '{path}' ({len(datasets)} dataset(s)).")


def main(args: argparse.Namespace) -> None:
    """Compute the claim metrics for every dataset and model found, and plot them.

    Parameters
    ----------
    args: argparse.Namespace
        Arguments from parse_args().

    Returns
    -------
    None
    """
    os.makedirs(args.output_dir, exist_ok=True)
    secrets = (
        import_secrets()
        if args.match_claims or args.build_summaries or args.measure_summaries
        else {}
    )
    jev_client = (
        JevClient(api_key=secrets["TYPESAFE_API_KEY"])
        if args.match_claims or args.measure_summaries
        else None
    )
    metric_summaries = {metric: {} for metric in METRICS}
    num_missing_requests = 0
    runs = {}
    for dataset in args.datasets:
        for model in args.models:
            path = os.path.join(
                args.items_dir,
                dataset,
                model,
                args.run_name,
                "scored",
                "direct.jsonl",
            )
            if not os.path.exists(path):
                print(f"Skipping {dataset} / {model}: no '{path}'.")
                continue
            runs[dataset, model] = read_jsonl(path)

    # The Jev requests all runs still need, for the progress bar over them
    cache_paths = {
        (dataset, model): os.path.join(
            args.output_dir, "candidate_matches", dataset, f"{model}.jsonl"
        )
        for dataset, model in runs
    }
    num_pending = sum(
        match_candidate_claims(
            records=records,
            num_samples=args.num_samples,
            cache_path=cache_paths[run],
            jev_client=None,
        )[1]
        for run, records in runs.items()
    )
    progress = (
        tqdm(total=num_pending, desc="Matching silver claims", unit="request")
        if jev_client is not None and num_pending
        else None
    )

    for (dataset, model), records in runs.items():
        matches, num_requests = match_candidate_claims(
            records=records,
            num_samples=args.num_samples,
            cache_path=cache_paths[dataset, model],
            jev_client=jev_client if args.match_claims else None,
            progress=progress,
        )
        if num_requests:
            print(
                f"{dataset} / {model}: {num_requests} silver claim(s) not matched "
                "yet; leaving out coverage (run with --match-claims)."
            )
            num_missing_requests += num_requests
        metrics = claim_metrics(
            records=records,
            num_samples=args.num_samples,
            min_samples=args.min_samples,
            matches=None if num_requests else matches,
        )

        for metric, values in metrics.items():
            metric_summaries[metric].setdefault(dataset, {})[model] = {
                "num_samples": list(range(args.min_samples, args.num_samples + 1)),
                "num_rows": len(values),
                metric: values.mean(axis=0).tolist(),
                f"{metric}_sem": (
                    values.std(axis=0, ddof=1) / np.sqrt(len(values))
                ).tolist(),
            }
        print(
            f"{dataset} / {model}: "
            + ", ".join(
                f"{metric} at k = {args.min_samples}: {values.mean(axis=0)[0]:.2f}, "
                f"at k = {args.num_samples}: {values.mean(axis=0)[-1]:.2f}"
                for metric, values in metrics.items()
            )
        )

    if progress is not None:
        progress.close()

    summarize_runs(
        runs=runs,
        jev_client=jev_client,
        secrets=secrets,
        args=args,
        metric_summaries=metric_summaries,
    )

    for metric, (name, ylabel, reference, kind) in METRICS.items():
        if not metric_summaries[metric]:
            print(f"Nothing to plot for {metric}.")
            continue
        if kind == "on_top":
            continue
        if kind == "bar":
            top_metric = next(
                (
                    other
                    for other, (*_, other_kind) in METRICS.items()
                    if other_kind == "on_top"
                ),
                None,
            )
            plot_grouped_bars(
                summary=metric_summaries[metric],
                metric=metric,
                ylabel=ylabel,
                path=os.path.join(args.output_dir, f"{name}.pdf"),
                top_summary=metric_summaries.get(top_metric) or None,
                top_metric=top_metric,
                top_label=METRICS[top_metric][1].removesuffix(" (%)")
                if top_metric is not None
                else None,
            )
            continue
        plot_datasets(
            summary=metric_summaries[metric],
            metric=metric,
            name=name,
            ylabel=ylabel,
            reference=reference,
            output_dir=args.output_dir,
            xlabel="Num. samples",
        )

    if num_missing_requests:
        print(
            f"Matching the remaining silver claims takes {num_missing_requests} Jev "
            "request(s) in all."
        )
    summary_path = os.path.join(args.output_dir, "belief_ablation.json")
    with open(summary_path, "w") as file:
        json.dump(metric_summaries, file, indent=2)
    print(f"Wrote '{summary_path}'.")


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description="Ablate the number of samples behind the belief state claims."
    )
    parser.add_argument("--items-dir", type=str, default="results/items")
    parser.add_argument(
        "--run-name", type=str, default="test"
    )
    parser.add_argument("--datasets", nargs="+", default=list(DATASETS))
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--num-samples", type=int, default=20)
    parser.add_argument("--min-samples", type=int, default=2)
    parser.add_argument(
        "--match-claims",
        action="store_true",
        help="Ask Jev to match the silver claims not cached yet (paid).",
    )
    parser.add_argument(
        "--summary-samples",
        nargs="+",
        type=int,
        default=[],
        help="Numbers of samples k to build summaries from, besides all of them (default: none, only the existing summaries).",
    )
    parser.add_argument(
        "--build-summaries",
        action="store_true",
        help="Build the summaries from k samples not cached yet (paid LLM calls).",
    )
    parser.add_argument(
        "--measure-summaries",
        action="store_true",
        help="Ask Jev which claims the summaries state, for those not cached yet (paid).",
    )
    parser.add_argument(
        "--use-batch-api",
        action="store_true",
        help="Build the summaries on the provider's Batch API.",
    )
    parser.add_argument("--batch-size", type=int, default=defaults.shared.BATCH_SIZE)
    parser.add_argument(
        "--output-dir", type=str, default="results/ablations/belief_states"
    )

    return parser.parse_args()


if __name__ == "__main__":
    main(args=parse_args())
