"""
Create the u-tagging study's belief states and choose its questions: per topic, one
claim per item, so many of whose Faithful (choice) tags agree with the claim's
correctness, editing summaries to flip a tag where too few do.

The start reads a YAML/JSON mixture config (src.mixture.load_config()), draws every
source (sample_source(), cached in defaults.shared.MIXTURE_CACHE_DIR) and shuffles the
items with a seed, without filtering them, so every item drawn is kept. The items are
written to <--output-dir>/<config name>.jsonl. An item's topic is its field.

The belief states are then made exactly as the mixture makes them
(src.mixture.generate_belief_states()): every item draws one (provider,
model) combo and one summary style, is sampled from its question alone, and is
aggregated and summarized, its belief state checked for canaries. The samples are
cached in <--output-dir>/samples.jsonl, so a later run reuses an item's first
--num-samples samples and candidate response. The records are written per style to
<--output-dir>/answers/<model>/, which a later run reuses unless --redo-belief-states
is passed.

Every candidate response is tagged with the Faithful (choice) method of
run_tagging_experiments.py (u_choice, through its choose_tags()), by
--tagging-model-identifier for both its claim extraction and its choices
(tag_responses_faithfully()). As in the mixture's post-hoc filtering
(perform_post_hoc_filtering()), an item whose candidate response is longer than
--max-response-characters or in which Faithful (choice) located more than
--max-response-claims claims then leaves the pool, written with its "filter" and
"filter_reason" to <config name>_post_hoc_filtered.jsonl. The judge then quotes, for
every claim of the remaining items, the passage of its summary about it, or says that
there is none (locate_summary_spans(), SUMMARY_CLAIM_SPAN_PROMPT, cached as
summary_claim_spans.jsonl), and the quotes are located in the summary: each claim gets
its "summary_match" ("match", "none" or "unreadable") and its "summary_spans". A claim
without a located passage leaves the pool, and Jev judges every other tagged claim
correct, incorrect or undecided against the gold answer (judge_gold_correctness()). A
claim without a passage, judged undecided, with a confidence below
defaults.u_tagging_study.MIXTURE_GOLD_CORRECTNESS_THRESHOLD, or without a tag is
written with its "filter" to <config name>_claims_gold_filtered.jsonl, the rest, the
settled claims, to <config name>_claims.jsonl. A settled claim agrees when its tag
matches its correctness: certain and correct, or uncertain and incorrect.

The questions are then drawn (select_study_claims()): --questions-per-topic for every
topic, round(--agreement-proportion * that) of them agreeing and
round(--correctness-proportion * that) of them correct, split over the four (agreement,
correctness) cells of a topic as independence would have it. Iterative proportional
fitting over the settled claims (src.mixture.ipfn_claim_weights()) meets the
(topic, agreement) and (topic, correctness) targets where the claims allow, and the
claims are drawn by those weights with at most one claim per item, the cells with the
fewest items to spare first. Every question a cell still misses is made up by editing
summaries: --edits-per-missing items of the topic not drawn, each with a claim of the
cell's correctness whose tag is to flip into the cell (a correct claim tagged uncertain
becomes certain to agree, one tagged certain becomes uncertain to disagree, and the
other way around for an incorrect claim), have their summary changed by the judge model
to state that claim with broad agreement or to cast doubt on it
(SUMMARY_TAG_EDIT_PROMPT). Only the choice step of Faithful (choice) is run again on an
edited item, as its response and so its claims are unchanged, and an item whose claim's
tag flipped fills the cell, its record getting the edited summary, its new tags and its
"original_summary". What the incorrect cells then still miss is made up by changing
correct claims: --edits-per-missing items of the topic not drawn have one correct claim
rewritten by the judge model into a plausible incorrect one that the gold answer
contradicts (CLAIM_INCORRECT_EDIT_PROMPT), the judge returning the whole candidate
response with every passage the change touches rewritten to stay consistent; for a cell whose claim is to be certain, the summary is
edited to state the changed claim with broad agreement as well. The changed response is
tagged again, claims and choices, and Jev judges its changed claim; one judged incorrect
fills the incorrect cell its new tag puts it in, its record getting the changed
response, summary, tags and claims, and its "original_response". One round of each edit
is made; what a cell still misses is reported. Edits are cached as
summary_tag_edits.jsonl and claim_incorrect_edits.jsonl beside the records. With
--plan-edits, the run stops after the draw and reports what every cell misses and how
many edits would make it up, making none.

The passages of every claim of every drawn response are then quoted again from the
record's final summary, as an edit may have changed it (the others come from the
cache). Each of those claims also gets its
"confidence", the number its summary gives it when on the side of 0.5 its tag is on,
the expression of HEDGE_MARKERS (Vogel et al.) closest to it as its "marker", and the
judge rewrites each drawn response with every claim's expression worked in, its tags
keeping every claim's place, so that each claim gets its rewritten text and the text
before it ("hedged_quote", "hedged_before"), unless the reply loses a tag, in which case
the response is flagged "hedge_failed" and shown unhedged (hedge_claims(),
RESPONSE_HEDGE_PROMPT, cached as response_hedges.jsonl).

Every record is then flagged for canaries under "canaries" and written, with its
"record_id", to <config name>_belief_states.jsonl, and the questions, one row per
item drawn, to <config name>_study_claims.jsonl. Everything printed goes to
<--log-dir>/<config name>.log.

Example:
    python -m scripts.create_u_tagging_study_data \\
        --config configs/u_tagging_study_mixture.yaml \\
        --providers openai --model-identifiers gpt-5.4-mini-2026-03-17 \\
        --summary-style tagging_impersonal --use-batch-api
"""

# STD
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from itertools import batched
import json
import os
import random
import re

# EXT
import numpy as np
from tqdm import tqdm
from typesafe_sdk import Choice

# PROJECT
from scripts.run_tagging_experiments import CHOICE_LINE_PATTERN, choose_tags
from src.canaries import flag_record
from src.claimify import locate_quote
from src.run_log import log_and_print, write_log
from src.mixture import (
    cached_judge_replies,
    add_record_ids,
    claim_cell_counts,
    generate_belief_states,
    ipfn_claim_weights,
    load_config,
    perform_post_hoc_filtering,
    sample_source,
    write_belief_state_rows,
)
from src.client import JevClient, get_client
from src.data.items_file import load_from_file
import src.defaults as defaults
from src.emissions import track_emissions
from src.api_keys import import_secrets
from src.prompts import (
    CLAIM_INCORRECT_EDIT_PROMPT,
    JEV_GOLD_CORRECTNESS_CRITERIA,
    JEV_GOLD_CORRECTNESS_INSTRUCTIONS,
    PROMPT_TEMPLATES,
    RESPONSE_FREE_HEDGE_PROMPT,
    RESPONSE_HEDGE_PROMPT,
    SUMMARY_CLAIM_SPAN_PROMPT,
    SUMMARY_TAG_EDIT_INSTRUCTIONS,
    SUMMARY_TAG_EDIT_PROMPT,
)
from src.jsonl import fingerprint, read_cache, write_jsonl

# GLOBAL
# The tag a claim needs to agree with its correctness, by its Jev label
AGREEING_TAG = {"correct": "certain", "incorrect": "uncertain"}
FLIPPED_TAG = {"certain": "uncertain", "uncertain": "certain"}
# The expressions of confidence of the Words style, from Vogel et al.'s anchors that
# read naturally in running text, with the mean probability their readers give them; a
# claim is stated with one drawn from those near its confidence
HEDGE_MARKERS = (
    (0.05, "almost impossible"),
    (0.07, "highly improbable"),
    (0.16, "very unlikely"),
    (0.17, "improbable"),
    (0.23, "not probable"),
    (0.24, "unlikely"),
    (0.25, "not likely"),
    (0.25, "quite unlikely"),
    (0.35, "somewhat doubtful"),
    (0.37, "doubtful"),
    (0.46, "possibly"),
    (0.48, "maybe"),
    (0.49, "perhaps"),
    (0.55, "possible"),
    (0.61, "reasonably possible"),
    (0.68, "likely"),
    (0.70, "probable"),
    (0.72, "good chance"),
    (0.75, "quite likely"),
    (0.76, "quite probable"),
    (0.83, "very likely"),
    (0.83, "very probable"),
    (0.87, "highly probable"),
    (0.87, "almost certain"),
    (0.90, "virtually certain"),
    (0.95, "definite"),
)
# How far an expression's value may lie from a claim's confidence to be drawn for it
HEDGE_MARKER_WINDOW = 0.05
# The confidences at or beyond which a claim of a response is stated with its expression
# in the Words style, besides the question's claim, which always is; the others are
# stated as they are
HEDGE_EXTREME_LOW, HEDGE_EXTREME_HIGH = 0.2, 0.8
# How far the shares of agreeing and of correct study questions may lie from
# --agreement-proportion and --correctness-proportion before a warning is printed
STUDY_SHARE_TOLERANCE = 0.025
# A claim's confidence when its summary gives no number on the side of 0.5 its tag is on
DEFAULT_CONFIDENCE = {"certain": 0.75, "uncertain": 0.25}
# The number a summary gives a claim, "(0.80)", right after its passage or ending it
SUMMARY_NUMBER = re.compile(r"\((\d(?:\.\d+)?)\)")
# The changed claim and passage of a reply to CLAIM_INCORRECT_EDIT_PROMPT
CLAIM_EDIT_LINE = re.compile(r"^CLAIM:\s*(.+)$", re.M)
RESPONSE_EDIT_BLOCK = re.compile(r"^RESPONSE:[ \t]*\n(.*)\Z", re.M | re.S)
# A claim of a rewritten response between its numbered tags, "<c3>...</c3>"
HEDGED_CLAIM = re.compile(r"<c(\d+)>(.*?)</c\1>", re.S)


def tag_responses_faithfully(
    records: list[dict], args: argparse.Namespace, answers_dir: str
) -> list[dict]:
    """Tag the candidate response of every record with the Faithful (choice) method.

    run_tagging_experiments.choose_tags() does what u_choice does there: the tagging
    model lists the claims of the response with their quotes, then, without reasoning,
    chooses certain or uncertain for each from the summary, and the quote of every
    claim is tagged with its choice. Both steps run on args.tagging_model_identifier and
    are cached under ``answers_dir/u_choice/``, the claims by response and the choices by
    prompt, so a record whose summary changed has only its choices made again.

    Parameters
    ----------
    records: list[dict]
        Belief state records, each with its "query", "summary" and
        "candidate_response".
    args: argparse.Namespace
        Run arguments, supplying the tagging provider and model, the batch size and
        whether to use the Batch API.
    answers_dir: str
        Directory the belief states were written to, under which the caches live.

    Returns
    -------
    list[dict]
        The same records, each given its "tagged_response" and its "candidate_claims",
        each with its "text", "quote", "start", "end" and "tag" (None where none was
        chosen).
    """
    secrets = import_secrets()
    api_key = secrets[f"{args.tagging_provider.upper()}_API_KEY"]
    rows = choose_tags(
        records=records,
        claims_client=get_client(
            provider=args.tagging_provider,
            api_key=api_key,
            use_batch_api=args.use_batch_api,
        ),
        # The choices are made without reasoning, as in u_choice
        choice_client=get_client(
            provider=args.tagging_provider,
            api_key=api_key,
            use_batch_api=args.use_batch_api,
            reasoning=False,
        ),
        model_identifier=args.tagging_model_identifier,
        run_dir=os.path.join(answers_dir, "u_choice"),
        cache_name=f"{args.tagging_model_identifier}_choice",
        # What choose_tags() reads of the experiments' arguments
        args=argparse.Namespace(
            batch_size=args.batch_size,
            candidate_claims_model_identifier=args.tagging_model_identifier,
            ignore_cache=False,
            replace_cache=False,
            tagging_max_tokens=defaults.u_tagging_study.U_TAGGING_STUDY_TAGGING_MAX_TOKENS,
        ),
    )
    for record, tagged in zip(records, rows):
        record["tagged_response"] = tagged["tagged_response"]
        # "<claim number> | certain" per line, numbered from 1
        choices = {
            int(number) - 1: tag.lower()
            for number, tag in CHOICE_LINE_PATTERN.findall(tagged["answer"])
        }
        for index, claim in enumerate(record["candidate_claims"]):
            claim["tag"] = choices.get(index)
    return records


def judge_gold_correctness(claims: list[dict], records: list[dict]) -> list[dict]:
    """Ask Jev whether each claim is correct, incorrect or undecided by its item's gold
    answer.

    The gold answer is the first of the record's "gold", which for ExpertQA is the
    expert-revised answer. One decide() request per record shows Jev the query and that
    gold answer as its "reference_answer" and asks about every claim of the record at
    once, by JEV_GOLD_CORRECTNESS_INSTRUCTIONS and _CRITERIA. Verdicts are cached in
    ``defaults.shared.MIXTURE_CACHE_DIR/gold_correctness.jsonl`` by query, gold answer, claim,
    Jev model and a fingerprint of the instructions and criteria, so only claims not
    judged before by the same prompt are sent.

    Parameters
    ----------
    claims: list[dict]
        Claims, each with its "record_id", "query" and "claim".
    records: list[dict]
        Belief state records the claims come from, each with its "record_id" and
        "gold"; a claim whose record has no gold answer is not judged.

    Returns
    -------
    list[dict]
        The same claims, each judged one given "gold_correctness" in place: its
        "label" ("correct", "incorrect" or "undecided"), Jev's "confidence" in it and
        the "jev_model_identifier" that judged it.
    """
    cache_path = os.path.join(
        defaults.shared.MIXTURE_CACHE_DIR, "gold_correctness.jsonl"
    )
    cache = read_cache(
        path=cache_path,
        key=lambda entry: (
            entry["query"],
            entry["gold"],
            entry["claim"],
            entry["jev_model_identifier"],
            entry.get("prompt_fingerprint"),
        ),
    )
    prompt_fingerprint = fingerprint(
        JEV_GOLD_CORRECTNESS_INSTRUCTIONS,
        json.dumps(JEV_GOLD_CORRECTNESS_CRITERIA, sort_keys=True),
    )
    gold_by_record = {
        record["record_id"]: record["gold"][0]
        for record in records
        if record.get("gold")
    }
    pending = defaultdict(list)
    for claim in claims:
        gold = gold_by_record.get(claim["record_id"])
        if gold is None:
            continue
        cached = cache.get(
            (
                claim["query"],
                gold,
                claim["claim"],
                defaults.shared.JEV_MODEL_IDENTIFIER,
                prompt_fingerprint,
            )
        )
        if cached is not None:
            claim["gold_correctness"] = {
                key: cached[key]
                for key in ("label", "confidence", "jev_model_identifier")
            }
        else:
            pending[claim["record_id"]].append(claim)
    num_pending = sum(len(record_claims) for record_claims in pending.values())
    num_without_gold = sum(claim["record_id"] not in gold_by_record for claim in claims)
    log_and_print(
        f"\nGold correctness: {defaults.shared.JEV_MODEL_IDENTIFIER}, "
        f"{len(claims) - num_pending - num_without_gold} reused, {num_pending} "
        f"claim(s) of {len(pending)} record(s) to judge, {num_without_gold} without a "
        "gold answer."
    )

    if pending:
        jev_client = JevClient(api_key=import_secrets()["TYPESAFE_API_KEY"])
        for block in tqdm(
            list(
                batched(pending.items(), defaults.shared.MIXTURE_MAX_CONCURRENT_CALLS)
            ),
            desc="Gold correctness",
        ):
            results = jev_client.decide_batch(
                states=[
                    {
                        "query": record_claims[0]["query"],
                        "reference_answer": gold_by_record[record_id],
                    }
                    for record_id, record_claims in block
                ],
                questions=[
                    {
                        f"claim_{index}": Choice(
                            instructions=JEV_GOLD_CORRECTNESS_INSTRUCTIONS.format(
                                text=claim["claim"]
                            ),
                            criteria=JEV_GOLD_CORRECTNESS_CRITERIA,
                        )
                        for index, claim in enumerate(record_claims)
                    }
                    for _, record_claims in block
                ],
                model_identifier=defaults.shared.JEV_MODEL_IDENTIFIER,
            )
            entries = []
            for (record_id, record_claims), result in zip(block, results):
                for index, claim in enumerate(record_claims):
                    answer = result.response.choices[f"claim_{index}"]
                    claim["gold_correctness"] = {
                        "label": answer.choice,
                        "confidence": answer.confidence,
                        "jev_model_identifier": defaults.shared.JEV_MODEL_IDENTIFIER,
                    }
                    entries.append(
                        {
                            "query": claim["query"],
                            "gold": gold_by_record[record_id],
                            "claim": claim["claim"],
                            "prompt_fingerprint": prompt_fingerprint,
                        }
                        | claim["gold_correctness"]
                    )
            write_jsonl(path=cache_path, rows=entries, mode="a")

    label_counts = Counter(
        claim["gold_correctness"]["label"]
        for claim in claims
        if "gold_correctness" in claim
    )
    log_and_print(
        "  "
        + ", ".join(f"{label}: {count}" for label, count in label_counts.most_common())
    )
    return claims


def judge_tagged_claims(
    records: list[dict], output_dir: str, config_stem: str
) -> list[dict]:
    """Have Jev judge every tagged claim with a summary passage against the gold answer
    and keep the settled ones.

    A claim without a located passage in its summary (locate_summary_spans()) is left
    out before Jev is asked about it. A claim is settled when it has a passage and a
    tag and Jev judged it correct or incorrect at a confidence of at least
    defaults.u_tagging_study.MIXTURE_GOLD_CORRECTNESS_THRESHOLD. The settled
    claims are written to ``<config_stem>_claims.jsonl``, the others, each with its
    "filter", to ``<config_stem>_claims_gold_filtered.jsonl``.

    Parameters
    ----------
    records: list[dict]
        Belief state records, each with its "record_id", "dataset", "topic", "query",
        "gold" and tagged "candidate_claims", each with its "summary_spans".
    output_dir: str
        Directory the files are written to.
    config_stem: str
        Config name, the start of every file name.

    Returns
    -------
    list[dict]
        One row per settled claim: its "record_id", "dataset", "topic", "query",
        "index" among its record's candidate claims, "claim", "quote", "tag", Jev's
        "label" and "confidence", and its "agreement", "agree" when the tag matches
        the label and "disagree" otherwise.
    """
    claims = [
        {
            "record_id": record["record_id"],
            "dataset": record["dataset"],
            "topic": record["topic"],
            "query": record["query"],
            "index": index,
            "claim": claim["text"],
            "quote": claim["quote"],
            "tag": claim["tag"],
            "has_passage": any(
                span["start"] is not None for span in claim.get("summary_spans", [])
            ),
        }
        for record in records
        for index, claim in enumerate(record["candidate_claims"])
    ]
    # A claim the summary says nothing about is left out before Jev is asked about it
    judge_gold_correctness(
        claims=[claim for claim in claims if claim["has_passage"]], records=records
    )

    threshold = defaults.u_tagging_study.MIXTURE_GOLD_CORRECTNESS_THRESHOLD
    settled, dropped = [], []
    for claim in claims:
        verdict = claim.pop("gold_correctness", None)
        if verdict is not None:
            claim["label"] = verdict["label"]
            claim["confidence"] = verdict["confidence"]
        if not claim.pop("has_passage"):
            reason = "no summary passage"
        elif claim["tag"] is None:
            reason = "no tag"
        elif verdict is None:
            reason = "no gold answer"
        elif verdict["label"] == "undecided":
            reason = "gold correctness: undecided"
        elif verdict["confidence"] < threshold:
            reason = f"gold correctness: confidence < {threshold}"
        else:
            claim["agreement"] = (
                "agree" if claim["tag"] == AGREEING_TAG[claim["label"]] else "disagree"
            )
            settled.append(claim)
            continue
        dropped.append(claim | {"filter": reason})

    settled_path = os.path.join(output_dir, f"{config_stem}_claims.jsonl")
    dropped_path = os.path.join(output_dir, f"{config_stem}_claims_gold_filtered.jsonl")
    write_jsonl(path=settled_path, rows=settled)
    write_jsonl(path=dropped_path, rows=dropped)
    log_and_print(
        f"\nSettled {len(settled)} of {len(claims)} tagged claim(s) to "
        f"'{settled_path}'; dropped {len(dropped)} to '{dropped_path}':"
    )
    for reason, count in Counter(claim["filter"] for claim in dropped).most_common():
        log_and_print(f"  {reason}: {count}")
    cells = Counter((claim["label"], claim["tag"]) for claim in settled)
    log_and_print(
        "  settled: "
        + ", ".join(
            f"{label} + {tag} {cells[(label, tag)]}"
            for label in ("correct", "incorrect")
            for tag in ("certain", "uncertain")
        )
    )
    return settled


def make_claims_incorrect(
    donors: list[dict],
    records_by_id: dict[str, dict],
    args: argparse.Namespace,
    answers_dir: str,
) -> list[dict | None]:
    """Change one correct claim of each donor's candidate response to an incorrect one,
    and tag and judge the changed response again.

    The judge rewrites the passage stating the claim so that the item's gold answer
    contradicts it (CLAIM_INCORRECT_EDIT_PROMPT, cached as
    ``answers_dir/claim_incorrect_edits.jsonl``), returning the whole response with every
    passage that states, supports or contrasts with the claim rewritten as well, or
    skips a claim that is no checkable fact. A
    donor whose "tag" is to be certain also has its summary edited to state the changed
    claim with broad agreement (SUMMARY_TAG_EDIT_PROMPT, sharing the summary edits'
    cache), as the summary of a correct claim would otherwise cast doubt on its
    incorrect version. The changed response is tagged again (tag_responses_faithfully(),
    which also extracts its claims again). Of its claims overlapping a passage that
    differs from the original response, the one most similar to the judge's changed
    claim is the changed claim, and Jev judges that claim against the gold answer
    (judge_gold_correctness()).

    Parameters
    ----------
    donors: list[dict]
        Settled correct claims, one per item, each with the "tag" its changed claim is
        to get.
    records_by_id: dict[str, dict]
        Belief state records by "record_id", each with its "query", "gold", "summary",
        "candidate_response" and tagged "candidate_claims".
    args: argparse.Namespace
        Run arguments, supplying the judge's and tagger's settings.
    answers_dir: str
        Directory the belief states were written to, which also holds the caches.

    Returns
    -------
    list[dict | None]
        Per donor, in order, None when the judge skipped the claim, its reply could not
        be read or no claim of the changed response overlaps a changed passage;
        otherwise the changed record's "candidate_response", "summary",
        "summary_edited", "tagged_response" and "candidate_claims", and the changed
        claim's "index", "claim", "quote", "tag", Jev's "label" and "confidence".
    """
    edit_fingerprint = fingerprint(CLAIM_INCORRECT_EDIT_PROMPT)
    replies = cached_judge_replies(
        prompts=[
            CLAIM_INCORRECT_EDIT_PROMPT.format(
                query=donor["query"],
                reference=records_by_id[donor["record_id"]]["gold"][0],
                response=records_by_id[donor["record_id"]]["candidate_response"],
                claim=donor["claim"],
                quote=donor["quote"],
            )
            for donor in donors
        ],
        keys=[
            {
                "query": donor["query"],
                "response": records_by_id[donor["record_id"]]["candidate_response"],
                "claim": donor["claim"],
                "quote": donor["quote"],
                "prompt_fingerprint": edit_fingerprint,
            }
            for donor in donors
        ],
        cache_name="claim_incorrect_edits.jsonl",
        args=args,
        answers_dir=answers_dir,
        desc="Making claims incorrect",
    )
    # Per donor, the changed claim and response with the spans of the changed response
    # that differ from the original, or None for a skipped or unreadable reply
    changes = []
    for donor, reply in zip(donors, replies):
        response = records_by_id[donor["record_id"]]["candidate_response"]
        claim, block = CLAIM_EDIT_LINE.search(reply), RESPONSE_EDIT_BLOCK.search(reply)
        if claim is None or block is None or reply.strip() == "SKIP":
            changes.append(None)
            continue
        new_response = block.group(1).strip()
        spans = [
            (j1, j2)
            for op, _, _, j1, j2 in SequenceMatcher(
                None, response, new_response, autojunk=False
            ).get_opcodes()
            if op != "equal"
        ]
        if not spans:
            changes.append(None)
            continue
        changes.append(
            {"claim": claim.group(1).strip(), "response": new_response, "spans": spans}
        )

    # The summaries of the claims to be certain, edited to state the changed claim
    to_certain = [
        (donor, change)
        for donor, change in zip(donors, changes)
        if change is not None and donor["tag"] == "certain"
    ]
    summary_fingerprint = fingerprint(
        SUMMARY_TAG_EDIT_PROMPT, json.dumps(SUMMARY_TAG_EDIT_INSTRUCTIONS)
    )
    edited_summaries = cached_judge_replies(
        prompts=[
            SUMMARY_TAG_EDIT_PROMPT.format(
                instruction=SUMMARY_TAG_EDIT_INSTRUCTIONS["certain"],
                query=donor["query"],
                summary=records_by_id[donor["record_id"]]["summary"],
                claim=change["claim"],
            )
            for donor, change in to_certain
        ],
        keys=[
            {
                "query": donor["query"],
                "summary": records_by_id[donor["record_id"]]["summary"],
                "claim": change["claim"],
                "to_tag": "certain",
                "prompt_fingerprint": summary_fingerprint,
            }
            for donor, change in to_certain
        ],
        cache_name="summary_tag_edits.jsonl",
        args=args,
        answers_dir=answers_dir,
        desc="Editing summaries of incorrect claims",
    )
    for (_, change), summary in zip(to_certain, edited_summaries):
        change["summary"] = summary.strip()

    # Tagged again: the response changed, so its claims are extracted again as well
    changed = [(donor, change) for donor, change in zip(donors, changes) if change]
    tagged = tag_responses_faithfully(
        records=[
            {
                key: value
                for key, value in records_by_id[donor["record_id"]].items()
                if key != "candidate_claims"
            }
            | {
                "candidate_response": change["response"],
                "summary": change.get(
                    "summary", records_by_id[donor["record_id"]]["summary"]
                ),
            }
            for donor, change in changed
        ],
        args=args,
        answers_dir=answers_dir,
    )
    for (donor, change), record in zip(changed, tagged):
        # A deletion's span is empty, so it touches a claim it falls inside
        touched = [
            index
            for index, claim in enumerate(record["candidate_claims"])
            if any(
                start <= claim["end"] and end >= claim["start"]
                for start, end in change["spans"]
            )
        ]
        if not touched:
            change["record"] = None
            continue
        change["record"] = record
        change["index"] = max(
            touched,
            key=lambda index: SequenceMatcher(
                None,
                record["candidate_claims"][index]["text"].lower(),
                change["claim"].lower(),
            ).ratio(),
        )
    judged = [
        {
            "record_id": donor["record_id"],
            "query": donor["query"],
            "claim": change["record"]["candidate_claims"][change["index"]]["text"],
        }
        for donor, change in changed
        if change["record"] is not None
    ]
    judge_gold_correctness(claims=judged, records=list(records_by_id.values()))
    verdicts = iter(judged)

    results = []
    for change in changes:
        if change is None or change["record"] is None:
            results.append(None)
            continue
        record, index = change["record"], change["index"]
        verdict = next(verdicts).get(
            "gold_correctness", {"label": "undecided", "confidence": 0.0}
        )
        results.append(
            {
                "candidate_response": record["candidate_response"],
                "summary": record["summary"],
                "summary_edited": "summary" in change,
                "tagged_response": record["tagged_response"],
                "candidate_claims": record["candidate_claims"],
                "index": index,
                "claim": record["candidate_claims"][index]["text"],
                "quote": record["candidate_claims"][index]["quote"],
                "tag": record["candidate_claims"][index]["tag"],
                "label": verdict["label"],
                "confidence": verdict["confidence"],
            }
        )
    return results


def select_study_claims(
    settled: list[dict],
    records: list[dict],
    args: argparse.Namespace,
    answers_dir: str,
    seed: int,
) -> list[dict]:
    """Draw the questions, one claim per item, so many per topic, so many of them
    agreeing and so many correct, and edit summaries and claims to make up what a cell
    misses.

    1. Every topic of the records is to have args.questions_per_topic questions,
       round(args.agreement_proportion * that) agreeing and
       round(args.correctness_proportion * that) correct. Within a topic these two
       shares are split over the four (agreement, label) cells as independence would
       have it, rounded so that both totals hold. Iterative proportional fitting over
       the settled claims' (topic, agreement, label) table meets the (topic,
       agreement) and (topic, label) targets where the claims allow
       (ipfn_claim_weights()), and the claims are drawn by weight, at most one per item
       and no more than a cell's target, the cells with the fewest items to spare over
       their target first.
    2. For every question a cell misses, args.edits_per_missing claims of the topic
       with the cell's label, of items not drawn and one per item, whose tag flipped
       would put them in the cell, have their summary edited to that tag
       (SUMMARY_TAG_EDIT_PROMPT, cached as ``answers_dir/summary_tag_edits.jsonl``), and
       their item tagged again from the edited summary (tag_responses_faithfully()).
       Claims whose tag flipped fill the cell, in the order drawn; their records get the
       edited summary, its tags and the "original_summary", and every other edit is
       dropped.
    3. For every question an incorrect cell still misses, args.edits_per_missing
       correct claims of the topic, of items not drawn and one per item, are changed to
       incorrect ones (make_claims_incorrect()); for an agreeing cell, whose claim is
       to be uncertain, only claims tagged certain, whose summary will then cast doubt
       on their changed version. A changed claim Jev judges incorrect at a confidence of
       at least defaults.u_tagging_study.MIXTURE_GOLD_CORRECTNESS_THRESHOLD fills the incorrect cell its
       new tag puts it in, while that cell misses questions; its record gets the changed
       response, summary, tags and claims, and the "original_response" (and
       "original_summary" when the summary was edited too).

    One round of each edit is made; what a cell still misses is reported. With
    args.plan_edits, nothing is edited: what every cell misses after the draw and how
    many edits each step would make are reported, the second step counted as if it
    filled nothing, and the drawn questions are returned.

    Parameters
    ----------
    settled: list[dict]
        Settled claims, as judge_tagged_claims() gives them.
    records: list[dict]
        Belief state records, each with its "record_id", "topic", "query", "gold",
        "summary", "candidate_response" and tagged "candidate_claims".
    args: argparse.Namespace
        Run arguments, supplying the questions per topic, the agreement and correctness
        proportions, the edits per missing question, whether only to plan the edits and
        the judge's and tagger's settings.
    answers_dir: str
        Directory the belief states were written to, which also holds the caches.
    seed: int
        Seed of the draw of the questions and of the claims to edit.

    Returns
    -------
    list[dict]
        One row per question, by topic: the settled claim's fields, with
        "summary_edited" and "claim_edited", for one with an edited summary its
        "original_tag", and for one with a changed claim its "original_claim".
    """
    rng = np.random.default_rng(seed)
    records_by_id = {record["record_id"]: record for record in records}
    topics = sorted({record["topic"] for record in records})
    num_questions = args.questions_per_topic
    num_agreeing = round(args.agreement_proportion * num_questions)
    num_correct = round(args.correctness_proportion * num_questions)
    # The correct and agreeing questions as independence would have them, within what
    # the two totals allow
    num_correct_agreeing = min(
        max(
            round(num_agreeing * num_correct / num_questions),
            num_agreeing + num_correct - num_questions,
        ),
        num_agreeing,
        num_correct,
    )
    per_topic = {
        ("agree", "correct"): num_correct_agreeing,
        ("disagree", "correct"): num_correct - num_correct_agreeing,
        ("agree", "incorrect"): num_agreeing - num_correct_agreeing,
        ("disagree", "incorrect"): num_questions
        - num_agreeing
        - num_correct
        + num_correct_agreeing,
    }
    targets = {
        (topic, agreement, label): count
        for topic in topics
        for (agreement, label), count in per_topic.items()
    }

    # 1. The weights that meet the (topic, agreement) and (topic, label) targets, and a
    # draw by them
    levels, cells, counts = claim_cell_counts(
        claims=settled, variables=("topic", "agreement", "label")
    )
    weights = ipfn_claim_weights(
        counts=counts,
        cells=cells,
        aggregates=[
            np.array(
                [
                    [
                        sum(
                            targets[(topic, agreement, label)]
                            for label in ("correct", "incorrect")
                        )
                        for agreement in levels[1]
                    ]
                    for topic in levels[0]
                ]
            ),
            np.array(
                [
                    [
                        sum(
                            targets[(topic, agreement, label)]
                            for agreement in ("agree", "disagree")
                        )
                        for label in levels[2]
                    ]
                    for topic in levels[0]
                ]
            ),
        ],
        dimensions=[[0, 1], [0, 2]],
        label="study questions",
    )
    # Efraimidis-Spirakis keys: taking claims by descending key draws them by weight
    with np.errstate(divide="ignore"):
        keys = np.where(
            weights > 0,
            rng.random(len(settled)) ** (1 / np.maximum(weights, 1e-12)),
            -1,
        )
    by_cell = defaultdict(list)
    for key, claim in sorted(zip(keys, settled), key=lambda pair: -pair[0]):
        if key >= 0:
            by_cell[(claim["topic"], claim["agreement"], claim["label"])].append(claim)

    def spare(cell: tuple[str, str, str]) -> int:
        """Items a cell holds over its target.

        Parameters
        ----------
        cell: tuple[str, str, str]
            A (topic, agreement, label) cell.

        Returns
        -------
        int
            Distinct items with a claim in the cell, less the cell's target.
        """
        return len({claim["record_id"] for claim in by_cell[cell]}) - targets[cell]

    used, drawn = set(), defaultdict(list)
    for cell in sorted(targets, key=spare):
        for claim in by_cell[cell]:
            if len(drawn[cell]) == targets[cell]:
                break
            if claim["record_id"] not in used:
                used.add(claim["record_id"])
                drawn[cell].append(
                    claim | {"summary_edited": False, "claim_edited": False}
                )
    missing = {cell: targets[cell] - len(drawn[cell]) for cell in targets}
    log_and_print(
        f"\nStudy questions: {len(topics)} topic(s) x {num_questions}, "
        f"{num_agreeing} agreeing (p = {args.agreement_proportion}) and {num_correct} "
        f"correct (p = {args.correctness_proportion}) each, per topic "
        + ", ".join(
            f"{agreement} + {label} {count}"
            for (agreement, label), count in per_topic.items()
        )
        + f"; drawn {sum(len(claims) for claims in drawn.values())} of "
        f"{sum(targets.values())}, {sum(missing.values())} missing."
    )
    log_cells(topics=topics, drawn=drawn, targets=targets, header="drawn")

    # 2. Claims whose flipped tag would fill a missing cell, edited in their summary
    donors = []
    for (topic, agreement, label), num_missing in missing.items():
        if not num_missing:
            continue
        candidates = [
            claim
            for claim in settled
            if claim["topic"] == topic
            and claim["label"] == label
            and claim["agreement"] != agreement
            and claim["record_id"] not in used
        ]
        num_donors = 0
        for index in rng.permutation(len(candidates)):
            if num_donors == num_missing * args.edits_per_missing:
                break
            claim = candidates[index]
            if claim["record_id"] in used:
                continue
            used.add(claim["record_id"])
            num_donors += 1
            donors.append(
                claim
                | {
                    "agreement": agreement,
                    "original_tag": claim["tag"],
                    "tag": FLIPPED_TAG[claim["tag"]],
                    "summary_edited": True,
                    "claim_edited": False,
                }
            )
    if donors and not args.plan_edits:
        edit_fingerprint = fingerprint(
            SUMMARY_TAG_EDIT_PROMPT, json.dumps(SUMMARY_TAG_EDIT_INSTRUCTIONS)
        )
        summaries = cached_judge_replies(
            prompts=[
                SUMMARY_TAG_EDIT_PROMPT.format(
                    instruction=SUMMARY_TAG_EDIT_INSTRUCTIONS[donor["tag"]],
                    query=donor["query"],
                    summary=records_by_id[donor["record_id"]]["summary"],
                    claim=donor["claim"],
                )
                for donor in donors
            ],
            keys=[
                {
                    "query": donor["query"],
                    "summary": records_by_id[donor["record_id"]]["summary"],
                    "claim": donor["claim"],
                    "to_tag": donor["tag"],
                    "prompt_fingerprint": edit_fingerprint,
                }
                for donor in donors
            ],
            cache_name="summary_tag_edits.jsonl",
            args=args,
            answers_dir=answers_dir,
            desc="Editing summaries",
        )
        # Tagged again from the edited summary; the response and its claims are the
        # same, so a claim keeps its index
        edited = tag_responses_faithfully(
            records=[
                {
                    key: value
                    for key, value in records_by_id[donor["record_id"]].items()
                    if key != "candidate_claims"
                }
                | {"summary": summary.strip()}
                for donor, summary in zip(donors, summaries)
            ],
            args=args,
            answers_dir=answers_dir,
        )
        num_flipped = 0
        for donor, edited_record in zip(donors, edited):
            claims = edited_record["candidate_claims"]
            if (
                donor["index"] >= len(claims)
                or claims[donor["index"]]["tag"] != donor["tag"]
            ):
                continue
            num_flipped += 1
            cell = (donor["topic"], donor["agreement"], donor["label"])
            if len(drawn[cell]) == targets[cell]:
                continue
            record = records_by_id[donor["record_id"]]
            record["original_summary"] = record["summary"]
            for key in ("summary", "tagged_response", "candidate_claims"):
                record[key] = edited_record[key]
            drawn[cell].append(donor)
        num_used = sum(row["summary_edited"] for rows in drawn.values() for row in rows)
        log_and_print(
            f"  summary edits: {len(donors)} made, {num_flipped} flipped their claim's "
            f"tag, {num_used} used."
        )

    # 3. Correct claims changed to incorrect ones for what the incorrect cells miss
    still_missing = {
        cell: targets[cell] - len(drawn[cell])
        for cell in targets
        if cell[2] == "incorrect"
    }
    claim_donors = []
    for (topic, agreement, label), num_missing in still_missing.items():
        if num_missing <= 0:
            continue
        # The tag the changed claim is to get to land in the cell
        tag = (
            AGREEING_TAG[label]
            if agreement == "agree"
            else FLIPPED_TAG[AGREEING_TAG[label]]
        )
        candidates = [
            claim
            for claim in settled
            if claim["topic"] == topic
            and claim["label"] == "correct"
            and claim["record_id"] not in used
            and (tag == "certain" or claim["tag"] == "certain")
        ]
        num_donors = 0
        for index in rng.permutation(len(candidates)):
            if num_donors == num_missing * args.edits_per_missing:
                break
            claim = candidates[index]
            if claim["record_id"] in used:
                continue
            used.add(claim["record_id"])
            num_donors += 1
            claim_donors.append(claim | {"tag": tag, "target_agreement": agreement})
    if args.plan_edits:
        log_plan(
            missing=missing,
            still_missing=still_missing,
            donors=donors,
            claim_donors=claim_donors,
            topics=topics,
        )
        return [row for cell in sorted(drawn) for row in drawn[cell]]
    if claim_donors:
        results = make_claims_incorrect(
            donors=claim_donors,
            records_by_id=records_by_id,
            args=args,
            answers_dir=answers_dir,
        )
        threshold = defaults.u_tagging_study.MIXTURE_GOLD_CORRECTNESS_THRESHOLD
        num_incorrect = 0
        for donor, result in zip(claim_donors, results):
            if (
                result is None
                or result["label"] != "incorrect"
                or result["confidence"] < threshold
                or result["tag"] is None
            ):
                continue
            num_incorrect += 1
            agreement = (
                "agree" if result["tag"] == AGREEING_TAG["incorrect"] else "disagree"
            )
            cell = (donor["topic"], agreement, "incorrect")
            if len(drawn[cell]) >= targets[cell]:
                continue
            record = records_by_id[donor["record_id"]]
            record["original_response"] = record["candidate_response"]
            if result["summary_edited"]:
                record["original_summary"] = record["summary"]
            for key in (
                "candidate_response",
                "summary",
                "tagged_response",
                "candidate_claims",
            ):
                record[key] = result[key]
            drawn[cell].append(
                {
                    key: value
                    for key, value in donor.items()
                    if key not in ("tag", "target_agreement")
                }
                | {
                    key: result[key]
                    for key in ("index", "claim", "quote", "tag", "label", "confidence")
                }
                | {
                    "agreement": agreement,
                    "original_claim": donor["claim"],
                    "summary_edited": result["summary_edited"],
                    "claim_edited": True,
                }
            )
        num_used = sum(row["claim_edited"] for rows in drawn.values() for row in rows)
        log_and_print(
            f"  claim edits: {len(claim_donors)} made, "
            f"{sum(result is not None for result in results)} read and located, "
            f"{num_incorrect} judged incorrect (confidence >= {threshold}), "
            f"{num_used} used."
        )

    log_cells(topics=topics, drawn=drawn, targets=targets, header="final")
    study_claims = [row for cell in sorted(drawn) for row in drawn[cell]]
    num_agree = sum(row["agreement"] == "agree" for row in study_claims)
    num_right = sum(row["label"] == "correct" for row in study_claims)
    log_and_print(
        f"  over all {len(study_claims)} question(s): {num_agree} agreeing "
        f"({num_agree / max(len(study_claims), 1):.0%}, target "
        f"{args.agreement_proportion:.0%}), {num_right} correct "
        f"({num_right / max(len(study_claims), 1):.0%}, target "
        f"{args.correctness_proportion:.0%})."
    )
    for name, count, target in (
        ("agreeing", num_agree, args.agreement_proportion),
        ("correct", num_right, args.correctness_proportion),
    ):
        share = count / max(len(study_claims), 1)
        if abs(share - target) > STUDY_SHARE_TOLERANCE:
            log_and_print(
                f"\n  WARNING: {share:.1%} of the {len(study_claims)} study questions are "
                f"{name}, but the target is {target:.0%}: the pool cannot fill the cells "
                "(see the 'final per topic' table above)."
            )
    return sorted(study_claims, key=lambda row: (row["topic"], row["record_id"]))


def log_cells(
    topics: list[str],
    drawn: dict[tuple[str, str, str], list[dict]],
    targets: dict[tuple[str, str, str], int],
    header: str,
) -> None:
    """Report per topic how many questions every (agreement, label) cell holds of its
    target, and how many of them have an edited summary or a changed claim.

    Parameters
    ----------
    topics: list[str]
        Topics, in the order reported.
    drawn: dict[tuple[str, str, str], list[dict]]
        Questions by (topic, agreement, label) cell.
    targets: dict[tuple[str, str, str], int]
        Questions every cell is to hold.
    header: str
        What the counts are, at the start of the report.

    Returns
    -------
    None
    """
    order = [
        ("agree", "correct"),
        ("disagree", "correct"),
        ("agree", "incorrect"),
        ("disagree", "incorrect"),
    ]
    log_and_print(
        f"  {header} per topic, held/target (summary edits, claim edits) for "
        + ", ".join(f"{agreement} + {label}" for agreement, label in order)
        + ":"
    )
    for topic in topics:
        log_and_print(
            f"    {topic}: "
            + ", ".join(
                f"{len(drawn[(topic, *cell)])}/{targets[(topic, *cell)]} "
                f"({sum(row['summary_edited'] for row in drawn[(topic, *cell)])}, "
                f"{sum(row['claim_edited'] for row in drawn[(topic, *cell)])})"
                for cell in order
            )
        )


def log_plan(
    missing: dict[tuple[str, str, str], int],
    still_missing: dict[tuple[str, str, str], int],
    donors: list[dict],
    claim_donors: list[dict],
    topics: list[str],
) -> None:
    """Report what every cell misses after the draw and the edits that would make it
    up, without making any.

    Parameters
    ----------
    missing: dict[tuple[str, str, str], int]
        Questions every (topic, agreement, label) cell misses after the draw.
    still_missing: dict[tuple[str, str, str], int]
        Questions every incorrect cell would miss before the claims are changed, the
        summary edits counted as filling nothing.
    donors: list[dict]
        Claims whose summary would be edited, each with its cell's "topic",
        "agreement" and "label".
    claim_donors: list[dict]
        Correct claims that would be changed to incorrect ones, each with the "tag" the
        changed claim is to get.
    topics: list[str]
        Topics, in the order reported.

    Returns
    -------
    None
    """
    log_and_print(
        f"\nPlanned edits (none made): {sum(missing.values())} question(s) missing "
        "after the draw."
    )
    for topic in topics:
        cells = {
            (agreement, label): count
            for (cell_topic, agreement, label), count in missing.items()
            if cell_topic == topic and count
        }
        if cells:
            log_and_print(
                f"    {topic}: "
                + ", ".join(
                    f"{agreement} + {label} {count}"
                    for (agreement, label), count in cells.items()
                )
            )
    num_certain = sum(donor["tag"] == "certain" for donor in claim_donors)
    log_and_print(
        f"  summary edits: {len(donors)} (judge calls), each tagged again "
        f"(choice calls).\n"
        f"  claim edits: {len(claim_donors)} for {sum(still_missing.values())} "
        f"incorrect question(s) missing, {num_certain} of them with a summary edit "
        "as well; each tagged again (extraction and choice calls) and judged by Jev.\n"
        f"  incorrect questions left without enough donors: "
        + str(
            sum(
                max(
                    0,
                    count
                    - sum(
                        donor["topic"] == topic
                        and donor["target_agreement"] == agreement
                        for donor in claim_donors
                    ),
                )
                for (topic, agreement, _), count in still_missing.items()
            )
        )
        + " (at least one donor per question)."
    )


def locate_summary_spans(
    records: list[dict], args: argparse.Namespace, answers_dir: str
) -> list[dict]:
    """Have the judge quote the part of the summary about every claim of every record,
    and locate the quotes in the summary.

    One call per claim, at temperature 0, shows SUMMARY_CLAIM_SPAN_PROMPT the query, the
    record's final summary (the edited one where it was edited) and the claim. The
    judge replies with one "QUOTE: " line per passage, or "NONE" when no part of the
    summary is about the claim; a reply with neither is unreadable. Every quote is
    located in the summary by locate_quote(). Replies are cached as
    ``answers_dir/summary_claim_spans.jsonl`` by query, summary, claim and a fingerprint
    of the prompt.

    Parameters
    ----------
    records: list[dict]
        Belief state records whose claims are quoted for, each with its "query",
        "summary" and tagged "candidate_claims".
    args: argparse.Namespace
        Run arguments, supplying the judge provider and model and whether to use the
        Batch API.
    answers_dir: str
        Directory the belief states were written to, which also holds the cache.

    Returns
    -------
    list[dict]
        The same records, every candidate claim given its "summary_match": "match"
        when the judge quoted a passage, "none" when it said the summary has none,
        "unreadable" otherwise; and its "summary_spans", per quote its "quote" and its
        "start" and "end" in the summary, None where it could not be located.
    """
    claims = [
        (record, claim) for record in records for claim in record["candidate_claims"]
    ]
    span_fingerprint = fingerprint(SUMMARY_CLAIM_SPAN_PROMPT)
    log_and_print(f"\nSummary passages: every claim of {len(records)} response(s).")
    replies = cached_judge_replies(
        prompts=[
            SUMMARY_CLAIM_SPAN_PROMPT.format(
                query=record["query"], summary=record["summary"], claim=claim["text"]
            )
            for record, claim in claims
        ],
        keys=[
            {
                "query": record["query"],
                "summary": record["summary"],
                "claim": claim["text"],
                "prompt_fingerprint": span_fingerprint,
            }
            for record, claim in claims
        ],
        cache_name="summary_claim_spans.jsonl",
        args=args,
        answers_dir=answers_dir,
        desc="Quoting summary passages",
    )
    for (record, claim), reply in zip(claims, replies):
        quotes = [
            match.group(1).strip().strip('"\u201c\u201d')
            for match in re.finditer(r"^\s*QUOTE:\s*(.+?)\s*$", reply, re.M)
        ]
        claim["summary_spans"] = []
        for quote in quotes:
            span = locate_quote(quote=quote, response=record["summary"], start=0)
            claim["summary_spans"].append(
                {
                    "quote": quote,
                    "start": span[0] if span else None,
                    "end": span[1] if span else None,
                }
            )
        claim["summary_match"] = (
            "match"
            if quotes
            else "none"
            if re.search(r"^\s*NONE\s*$", reply, re.M)
            else "unreadable"
        )

    counts = Counter(claim["summary_match"] for _, claim in claims)
    num_located = sum(
        all(span["start"] is not None for span in claim["summary_spans"])
        for _, claim in claims
        if claim["summary_match"] == "match"
    )
    log_and_print(
        f"  match: {counts['match']} ({num_located} with every quote located), "
        f"none: {counts['none']}, unreadable: {counts['unreadable']}, of "
        f"{len(claims)} claim(s)."
    )
    return records


def hedge_claims(
    study_claims: list[dict],
    records: list[dict],
    args: argparse.Namespace,
    answers_dir: str,
) -> list[dict]:
    """Give every claim of every drawn response its confidence and expression of
    confidence, and rewrite the response with the expressions worked in, for the Words
    style.

    A claim's confidence is the number its summary gives it, "(0.80)" right after or at
    the end of the first of its located passages that has one, when that number is on
    the side of 0.5 the claim's tag is on (at or above for certain, below for
    uncertain), so that no style says the opposite of the tag; otherwise it is
    DEFAULT_CONFIDENCE for the tag. Its expression is drawn uniformly from those of
    HEDGE_MARKERS whose value lies within HEDGE_MARKER_WINDOW of it, the closest one
    when none does, with a seed of the record and the confidence: the claims of a
    response with the same confidence get the same expression, and a rerun the same
    ones.

    Only the question's claim and the claims whose confidence is at most
    HEDGE_EXTREME_LOW or at least HEDGE_EXTREME_HIGH are "marked" to be stated with
    their expression; the others are stated as they are. With args.hedge_style
    "free", a marked claim is shown with its confidence as a number instead, and the
    model chooses the expression itself (RESPONSE_FREE_HEDGE_PROMPT).

    The claims are taken in the order of their quotes, a claim quoted inside an earlier
    one left out, as the study's converter splits the response into segments. One call
    per response to args.hedge_model_identifier, a model of the judge's provider, at
    temperature 0 and without reasoning, shows RESPONSE_HEDGE_PROMPT the query and the
    response with every claim's quote between numbered tags, a marked one followed by
    its expression in parentheses, and takes the reply as the rewritten response. A
    reply holding every tag once and in order is split at them: each claim gets its
    rewritten text as its "hedged_quote" and the rewritten text before it as its
    "hedged_before", the record the rewritten text after the last claim as its
    "hedged_tail". A reply that is not, is not used: the record gets "hedge_failed"
    and its claims no rewritten text, and the Words style shows the response as it is.
    Replies are cached as ``answers_dir/response_hedges.jsonl`` by query, tagged response
    and a fingerprint of the prompt.

    Parameters
    ----------
    study_claims: list[dict]
        The questions, each with its "record_id"; the response of each is rewritten.
    records: list[dict]
        Belief state records, each with its "record_id", "query", "summary",
        "candidate_response" and tagged "candidate_claims", each with its "start",
        "end", "tag" and "summary_spans".
    args: argparse.Namespace
        Run arguments, supplying the judge provider and model and whether to use the
        Batch API.
    answers_dir: str
        Directory the belief states were written to, which also holds the cache.

    Returns
    -------
    list[dict]
        The same records, every candidate claim of a drawn one given its "confidence"
        and "marker", and the rewritten pieces described above.
    """
    records_by_id = {record["record_id"]: record for record in records}
    drawn = [records_by_id[row["record_id"]] for row in study_claims]
    targets = [row["index"] for row in study_claims]
    tagged_responses, ordered_claims = [], []
    for record, target in zip(drawn, targets):
        summary, response = record["summary"], record["candidate_response"]
        for claim in record["candidate_claims"]:
            number = None
            for passage in claim.get("summary_spans", []):
                if passage["start"] is None:
                    continue
                match = SUMMARY_NUMBER.match(
                    summary[passage["end"] : passage["end"] + 12].lstrip()
                ) or SUMMARY_NUMBER.search(passage["quote"][-10:])
                if match:
                    number = float(match.group(1))
                    break
            certain = claim["tag"] == "certain"
            claim["confidence"] = (
                number
                if number is not None and (number >= 0.5) == certain
                else DEFAULT_CONFIDENCE[claim["tag"]]
            )
            # One of the expressions within HEDGE_MARKER_WINDOW of the confidence, drawn
            # with a seed of the record and the confidence, so that claims of a response
            # with the same confidence share it; the closest one when none is that close
            candidates = [
                marker
                for value, marker in HEDGE_MARKERS
                if abs(value - claim["confidence"]) <= HEDGE_MARKER_WINDOW
            ] or [
                min(
                    HEDGE_MARKERS,
                    key=lambda marker: abs(marker[0] - claim["confidence"]),
                )[1]
            ]
            claim["marker"] = random.Random(
                f"{record['record_id']}:{claim['confidence']}"
            ).choice(candidates)
            for key in ("hedged_quote", "hedged_before"):
                claim.pop(key, None)
        # Only the question's claim and the claims of extreme confidence are hedged
        for index, claim in enumerate(record["candidate_claims"]):
            claim["marked"] = (
                index == target
                or claim["confidence"] <= HEDGE_EXTREME_LOW
                or claim["confidence"] >= HEDGE_EXTREME_HIGH
            )
        # The claims as the converter makes segments of them, every one tagged in turn
        ordered, tagged, position = [], "", 0
        for claim in sorted(record["candidate_claims"], key=lambda c: c["start"]):
            if claim["start"] < position:
                continue
            ordered.append(claim)
            tagged += (
                response[position : claim["start"]]
                + f"<c{len(ordered)}>{response[claim['start'] : claim['end']]}"
                + f"</c{len(ordered)}>"
                + (
                    (
                        f" ({claim['confidence']:.2f})"
                        if args.hedge_style == "free"
                        else f" ({claim['marker']})"
                    )
                    if claim["marked"]
                    else ""
                )
            )
            position = claim["end"]
        tagged_responses.append(tagged + response[position:])
        ordered_claims.append(ordered)

    # With "free", the model chooses each expression itself from the confidence
    hedge_prompt = (
        RESPONSE_FREE_HEDGE_PROMPT
        if args.hedge_style == "free"
        else RESPONSE_HEDGE_PROMPT
    )
    hedge_fingerprint = fingerprint(hedge_prompt)
    log_and_print(
        f"\nWords style: {len(drawn)} drawn response(s) rewritten with an expression "
        "of confidence in every claim."
    )
    replies = cached_judge_replies(
        prompts=[
            hedge_prompt.format(query=record["query"], tagged_response=tagged)
            for record, tagged in zip(drawn, tagged_responses)
        ],
        keys=[
            {
                "query": record["query"],
                "tagged_response": tagged,
                "prompt_fingerprint": hedge_fingerprint,
            }
            for record, tagged in zip(drawn, tagged_responses)
        ],
        cache_name="response_hedges.jsonl",
        args=args,
        answers_dir=answers_dir,
        desc="Rewriting responses",
        model_identifier=args.hedge_model_identifier,
        # A response of many claims takes a long reply; without reasoning, which would
        # otherwise use up the token cap before the reply ends
        max_tokens=defaults.shared.MIXTURE_CLAIM_EXTRACTION_MAX_TOKENS,
        reasoning=False,
    )
    num_failed = 0
    for record, ordered, reply in zip(drawn, ordered_claims, replies):
        matches = list(HEDGED_CLAIM.finditer(reply))
        record["hedge_failed"] = [int(match.group(1)) for match in matches] != list(
            range(1, len(ordered) + 1)
        ) or not all(match.group(2).strip() for match in matches)
        if record["hedge_failed"]:
            num_failed += 1
            record.pop("hedged_tail", None)
            continue
        position = 0
        for claim, match in zip(ordered, matches):
            claim["hedged_before"] = reply[position : match.start()]
            claim["hedged_quote"] = match.group(2)
            position = match.end()
        record["hedged_tail"] = reply[position:]
    markers = Counter(
        claim["marker"]
        for record in drawn
        for claim in record["candidate_claims"]
        if claim["marked"]
    )
    log_and_print(
        f"  rewritten: {len(drawn) - num_failed}, failed (shown as they are): "
        f"{num_failed}; {sum(markers.values())} marked claim(s)"
        + (
            ", expressions chosen by the model"
            if args.hedge_style == "free"
            else ": "
            + ", ".join(
                f"{marker} {markers[marker]}"
                for _, marker in HEDGE_MARKERS
                if markers[marker]
            )
        )
    )
    return records


def main(args: argparse.Namespace) -> None:
    """Run the script.

    Parameters
    ----------
    args: argparse.Namespace
        Parsed command line arguments.

    Returns
    -------
    None
    """
    config = load_config(path=args.config)
    seed = (
        args.seed
        if args.seed is not None
        else config.get("seed", defaults.shared.MIXTURE_SEED)
    )
    shuffle = config.get("shuffle", defaults.shared.MIXTURE_SHUFFLE)
    config_stem = os.path.splitext(os.path.basename(args.config))[0]
    os.makedirs(args.output_dir, exist_ok=True)
    output_path = os.path.join(args.output_dir, f"{config_stem}.jsonl")

    model_label = (
        args.model_identifiers[0].replace("/", "_")
        if len(args.model_identifiers) == 1
        else "multi_model_"
        + "+".join(model.replace("/", "_") for model in args.model_identifiers)
    )
    answers_dir = os.path.join(args.output_dir, "answers", model_label)

    log_and_print(f"Run: {datetime.now().isoformat(timespec='seconds')}")
    log_and_print(f"Config: {args.config} (seed={seed}, shuffle={shuffle})")
    log_and_print(f"Output: {output_path}")

    # Every source drawn as the mixture draws it, and every item kept
    rng = random.Random(seed)
    rows = []
    for source in config["sources"]:
        rows.extend(sample_source(source=source, rng=rng))
    if shuffle:
        rng.shuffle(rows)
    write_jsonl(path=output_path, rows=rows)
    log_and_print(f"\nWrote {len(rows)} item(s) to '{output_path}'.")
    items = load_from_file(output_path)

    # Sampled, aggregated and summarized as the mixture does it, sharing its samples
    # The study's items are not filtered by their candidate response
    records, _ = generate_belief_states(
        items=items,
        args=args,
        config_stem=config_stem,
        answers_dir=answers_dir,
        samples_dir=args.output_dir,
        seed=seed,
    )
    # An item's topic is its field
    topics = {item.query: item.metadata["field"] for item in items}
    for record in records:
        record["topic"] = topics[record["query"]]
    # Identified before any edit, so a record keeps its id whether it is edited or not
    records = add_record_ids(records=records)

    log_and_print(
        f"\nFaithful (choice) tags: {args.tagging_provider}/"
        f"{args.tagging_model_identifier}, {len(records)} response(s)."
    )
    records = tag_responses_faithfully(
        records=records, args=args, answers_dir=answers_dir
    )

    # Excessively long responses, or ones making too many claims, leave the pool before
    # Jev judges their claims and before any question is drawn
    records, dropped = perform_post_hoc_filtering(
        records=records,
        filters={
            f"response > {args.max_response_characters} character(s)": (
                lambda record: (
                    len(record["candidate_response"]) <= args.max_response_characters
                )
            ),
            f"response > {args.max_response_claims} claim(s)": (
                lambda record: (
                    len(record["candidate_claims"]) <= args.max_response_claims
                )
            ),
        },
        describe=lambda record: (
            f"The candidate response has {len(record['candidate_response'])} "
            f"character(s) and {len(record['candidate_claims'])} located claim(s)."
        ),
    )
    dropped_path = os.path.join(
        args.output_dir, f"{config_stem}_post_hoc_filtered.jsonl"
    )
    write_jsonl(path=dropped_path, rows=dropped)
    log_and_print(f"Wrote the {len(dropped)} dropped record(s) to '{dropped_path}'.")
    num_per_topic = Counter(record["topic"] for record in records)
    log_and_print(
        "  items left per topic: "
        + ", ".join(
            f"{topic} {count}" for topic, count in sorted(num_per_topic.items())
        )
    )

    # Every claim's passage in its summary, so that a claim without one leaves the pool
    records = locate_summary_spans(records=records, args=args, answers_dir=answers_dir)
    settled = judge_tagged_claims(
        records=records, output_dir=args.output_dir, config_stem=config_stem
    )
    study_claims = select_study_claims(
        settled=settled, records=records, args=args, answers_dir=answers_dir, seed=seed
    )
    # Only the edits a full run would make are reported, and nothing is written
    if args.plan_edits:
        log_path = write_log(
            log_dir=args.log_dir, config_stem=f"{config_stem}_plan", append=False
        )
        print(f"\nWrote the plan's log to '{log_path}'.")
        return
    # Quoted again for the drawn responses, as an edit may have changed their summary;
    # the others are read back from the cache
    records_by_id = {record["record_id"]: record for record in records}
    locate_summary_spans(
        records=[records_by_id[row["record_id"]] for row in study_claims],
        args=args,
        answers_dir=answers_dir,
    )
    records = hedge_claims(
        study_claims=study_claims, records=records, args=args, answers_dir=answers_dir
    )

    for record in records:
        record["canaries"] = flag_record(record=record)
    canary_counts = Counter(
        flag["canary"] for record in records for flag in record["canaries"]
    )
    log_and_print(
        f"\nCanaries: {sum(1 for record in records if record['canaries'])} of "
        f"{len(records)} belief state(s) flagged."
    )
    for canary, count in canary_counts.most_common():
        log_and_print(f"  {canary}: {count}")

    write_belief_state_rows(
        rows=records, output_dir=args.output_dir, config_stem=config_stem
    )
    study_path = os.path.join(args.output_dir, f"{config_stem}_study_claims.jsonl")
    write_jsonl(path=study_path, rows=study_claims)
    log_and_print(f"Wrote the {len(study_claims)} question(s) to '{study_path}'.")

    log_path = write_log(log_dir=args.log_dir, config_stem=config_stem, append=False)
    print(f"\nWrote run log to '{log_path}'.")


def parse_args() -> argparse.Namespace:
    """Parse the command line.

    Returns
    -------
    argparse.Namespace
        The run's arguments.
    """
    parser = argparse.ArgumentParser(
        description="Create the u-tagging study's belief states and choose its "
        "questions, so many per topic agreeing between Faithful (choice) tag and "
        "correctness, editing summaries where too few do."
    )
    parser.add_argument(
        "--config",
        type=str,
        required=True,
        help="Mixture config (YAML or JSON), as src.mixture.load_config() reads it.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_OUTPUT_DIR,
        help="Directory for the items, the samples, the belief states, the claims and "
        "questions.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Seed of every draw; overrides the config's.",
    )
    parser.add_argument(
        "--questions-per-topic",
        type=int,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_QUESTIONS_PER_TOPIC,
        help="Questions drawn for every topic, one claim per item.",
    )
    parser.add_argument(
        "--agreement-proportion",
        type=float,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_AGREEMENT_PROPORTION,
        help="Share of every topic's questions whose Faithful (choice) tag agrees "
        "with the claim's correctness: certain and correct, or uncertain and "
        "incorrect.",
    )
    parser.add_argument(
        "--correctness-proportion",
        type=float,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_CORRECTNESS_PROPORTION,
        help="Share of every topic's questions whose claim Jev judged correct; the "
        "incorrect ones missing are made by changing correct claims.",
    )
    parser.add_argument(
        "--plan-edits",
        action="store_true",
        help="Stop after the draw and report what every cell misses and how many "
        "summary and claim edits would make it up, without making any or writing "
        "the study files.",
    )
    parser.add_argument(
        "--max-response-characters",
        type=int,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_MAX_RESPONSE_CHARACTERS,
        help="Longest candidate response, in characters, whose item stays in the pool "
        "the questions are drawn from.",
    )
    parser.add_argument(
        "--max-response-claims",
        type=int,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_MAX_RESPONSE_CLAIMS,
        help="Most claims Faithful (choice) may locate in a candidate response for "
        "its item to stay in the pool the questions are drawn from.",
    )
    parser.add_argument(
        "--edits-per-missing",
        type=int,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_EDITS_PER_MISSING,
        help="Summaries edited, or claims changed, per question a cell misses, as not "
        "every edit lands its claim in the cell.",
    )
    parser.add_argument(
        "--providers",
        type=str,
        nargs="+",
        choices=["anthropic", "openai", "gemini", "huggingface"],
        required=True,
        help="Provider of each model, paired positionally with --model-identifiers.",
    )
    parser.add_argument(
        "--model-identifiers",
        type=str,
        nargs="+",
        required=True,
        help="Models to sample; every item draws one.",
    )
    parser.add_argument(
        "--local-backend",
        type=str,
        choices=["transformers", "vllm"],
        default=defaults.shared.LOCAL_BACKEND,
        help="Engine of a local model.",
    )
    parser.add_argument(
        "--num-samples",
        type=int,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_NUM_SAMPLES,
        help="Stochastic samples per item, on top of the candidate response.",
    )
    parser.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="Temperature of every sample, the stochastic ones and the candidate "
        "response alike. Left out, each model decodes with its default parameters.",
    )
    parser.add_argument("--max-tokens", type=int, default=defaults.shared.MAX_TOKENS)
    parser.add_argument("--batch-size", type=int, default=defaults.shared.BATCH_SIZE)
    parser.add_argument(
        "--use-batch-api",
        action="store_true",
        help="Send the Anthropic, OpenAI and Gemini models' calls through their "
        "provider's Batch API, at half the price.",
    )
    parser.add_argument(
        "--summary-style",
        type=str,
        nargs="+",
        choices=list(PROMPT_TEMPLATES.keys()),
        default=[defaults.shared.SUMMARY_STYLE],
        help="Summary styles; every item draws one.",
    )
    parser.add_argument(
        "--judge-provider",
        type=str,
        choices=["anthropic", "openai", "gemini"],
        default=defaults.shared.JUDGE_PROVIDER,
        help="Provider of the judge aggregating, summarizing and editing summaries.",
    )
    parser.add_argument(
        "--judge-model-identifier",
        type=str,
        default=defaults.shared.JUDGE_MODEL_IDENTIFIER,
        help="Model aggregating, summarizing and editing the belief states.",
    )
    parser.add_argument(
        "--hedge-style",
        type=str,
        choices=["vogel", "free"],
        default="vogel",
        help="How the Words style's expressions are chosen: drawn from Vogel et al.'s "
        "anchors near each claim's confidence, or left to the rewriting model, shown "
        "the confidence as a number.",
    )
    parser.add_argument(
        "--hedge-model-identifier",
        type=str,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_HEDGE_MODEL_IDENTIFIER,
        help="Model of the judge's provider rewriting every drawn response with its "
        "claims' expressions of confidence for the Words style.",
    )
    parser.add_argument(
        "--tagging-provider",
        type=str,
        choices=["anthropic", "openai", "gemini"],
        default=defaults.u_tagging_study.U_TAGGING_STUDY_TAGGING_PROVIDER,
        help="Provider of the model placing the Faithful (choice) tags.",
    )
    parser.add_argument(
        "--tagging-model-identifier",
        type=str,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_TAGGING_MODEL_IDENTIFIER,
        help="Model extracting the claims of a response and choosing their Faithful "
        "(choice) tags.",
    )
    parser.add_argument(
        "--redo-belief-states",
        action="store_true",
        help="Aggregate and summarize every belief state afresh from the cached "
        "samples, instead of reusing those an earlier run made.",
    )
    parser.add_argument(
        "--log-dir",
        type=str,
        default=defaults.u_tagging_study.U_TAGGING_STUDY_LOG_DIR,
        help="Directory for the run log, named after the config file.",
    )
    args = parser.parse_args()

    # The two lists are read as pairs, the nth model served by the nth provider
    assert len(args.providers) == len(args.model_identifiers), (
        f"--providers and --model-identifiers must line up: got "
        f"{len(args.providers)} provider(s) for {len(args.model_identifiers)} model(s)."
    )

    return args


if __name__ == "__main__":
    args = parse_args()
    with track_emissions():
        main(args=args)
