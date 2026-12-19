"""
Silver tags: the reference the tags of every approach are evaluated against.

produce_silver_tags() extracts the claims of a candidate response with Claimify and
tags each by the share of the item's judge samples, stochastic samples of the target
model that no approach sees, that TypeSafe's decision API (Jev) finds to support it, as
measure_sample_support() measures it. A claim supported at least
defaults.u_tagging.CERTAIN_SUPPORT_THRESHOLD is certain, any other uncertain. The tags
are placed around the stretch of the response each claim was quoted from.
"""

# EXT
from tqdm import tqdm
from typesafe_sdk import Choice

# PROJECT
from .. import defaults
from ..claimify import extract_claims
from ..client import JevClient, LLMClient
from ..prompts import (
    JEV_CLAIM_SUPPORT_CRITERIA,
    JEV_CLAIM_SUPPORT_INSTRUCTIONS,
)
from .tags import TAG_PATTERN, insert_claim_tags


def measure_sample_support(
    records: list[dict],
    jev_client: JevClient,
    jev_model_identifier: str = defaults.shared.JEV_MODEL_IDENTIFIER,
) -> list[dict]:
    """Measure the share of each item's judge samples that support each of its statements.

    TypeSafe's decision API (Jev) is asked once per judge sample of an item, about every
    statement of the item at once, so that each sample is sent once rather than once per
    statement. The state holds the query and the sample, stripped of its tags, and every
    statement is one question. A sample supports a statement when it answers "yes" with
    a confidence above defaults.u_tagging.JEV_SUPPORT_CONFIDENCE_THRESHOLD. The statements are
    self-contained claims, as Claimify extracts them for the silver tags, each asked
    about on its own (JEV_CLAIM_SUPPORT_*).

    Parameters
    ----------
    records: list[dict]
        One record per item, with its "query", its "judge_samples", each with its
        "text" and "index", and its "statements", each with its "text".
    jev_client: JevClient
        Client of TypeSafe's decision API.
    jev_model_identifier: str
        Jev model deciding whether a sample supports a statement.

    Returns
    -------
    list[dict]
        Per record, in the order given, the "jev_model_identifier" that decided its
        statements and the "jev_input_tokens" it took; empty for a record without
        statements, which the decision API takes no request for. Every statement is
        given, in place, its "supporting_samples" by their index and its "support",
        the share of judge samples that support it.
    """
    usage = []
    for record in tqdm(records, desc="Sample support"):
        if not record["statements"]:
            usage.append({})
            continue
        results = jev_client.decide_batch(
            states=[
                {
                    "query": record["query"],
                    "sample": TAG_PATTERN.sub("", sample["text"]).strip(),
                }
                for sample in record["judge_samples"]
            ],
            questions={
                f"statement_{index}": Choice(
                    instructions=JEV_CLAIM_SUPPORT_INSTRUCTIONS.format(
                        text=statement["text"]
                    ),
                    criteria=JEV_CLAIM_SUPPORT_CRITERIA,
                )
                for index, statement in enumerate(record["statements"])
            },
            model_identifier=jev_model_identifier,
        )
        for index, statement in enumerate(record["statements"]):
            answers = [
                result.response.choices[f"statement_{index}"] for result in results
            ]
            statement["supporting_samples"] = [
                sample["index"]
                for sample, answer in zip(record["judge_samples"], answers)
                if answer.choice == "yes"
                and answer.confidence
                > defaults.u_tagging.JEV_SUPPORT_CONFIDENCE_THRESHOLD
            ]
            statement["support"] = len(statement["supporting_samples"]) / len(
                record["judge_samples"]
            )
        usage.append(
            {
                "jev_model_identifier": results[0].response.model,
                "jev_input_tokens": sum(
                    result.response.usage.input_tokens or 0 for result in results
                ),
            }
        )

    return usage


def produce_silver_tags(
    records: list[dict],
    extraction_client: LLMClient,
    extraction_model_identifier: str,
    jev_client: JevClient,
    jev_model_identifier: str = defaults.shared.JEV_MODEL_IDENTIFIER,
    batch_size: int = defaults.shared.BATCH_SIZE,
) -> list[dict]:
    """Tag each candidate response from how many of its judge samples support its claims.

    1. The claims of every candidate response are extracted with the Claimify pipeline
       of src/claimify.py, each with the stretch of the response it was quoted from.
    2. measure_sample_support() measures the share of the item's judge samples that
       support each claim, reading the claims as self-contained.
    3. A claim is certain when its support is at least
       defaults.u_tagging.CERTAIN_SUPPORT_THRESHOLD, the threshold the evaluation holds a tag to,
       and uncertain otherwise. insert_claim_tags() tags the stretches of the located
       claims; a claim that was not located is left untagged.

    Parameters
    ----------
    records: list[dict]
        One record per item, with its "query", its untagged "candidate_response" and its
        "judge_samples", each with its "text" and "index".
    extraction_client: LLMClient
        Client serving the claim extraction model; a GeminiClient built with
        use_batch_api=True sends each Claimify stage as one Batch API job.
    extraction_model_identifier: str
        Model extracting the claims.
    jev_client: JevClient
        Client of TypeSafe's decision API.
    jev_model_identifier: str
        Jev model deciding whether a sample supports a claim.
    batch_size: int
        Responses per batched call of a Claimify stage.

    Returns
    -------
    list[dict]
        Per record, in the order given, its "tagged_response", and under
        "silver_claims" the claims of its candidate response, each with its "text",
        "quote", "start" and "end" as extract_claims() gives them, the
        "supporting_samples" by their index, its "support" and its "tag". A record
        whose response has claims also holds the "jev_model_identifier" that decided
        them and the "jev_input_tokens" it took.
    """
    claims_per_record = extract_claims(
        client=extraction_client,
        questions=[record["query"] for record in records],
        responses=[record["candidate_response"] for record in records],
        model_identifier=extraction_model_identifier,
        batch_size=batch_size,
    )
    usage = measure_sample_support(
        records=[
            {
                "query": record["query"],
                "judge_samples": record["judge_samples"],
                "statements": claims,
            }
            for record, claims in zip(records, claims_per_record)
        ],
        jev_client=jev_client,
        jev_model_identifier=jev_model_identifier,
    )

    rows = []
    for record, claims, record_usage in zip(records, claims_per_record, usage):
        for claim in claims:
            claim["tag"] = (
                "certain"
                if claim["support"] >= defaults.u_tagging.CERTAIN_SUPPORT_THRESHOLD
                else "uncertain"
            )
        rows.append(
            {
                "tagged_response": insert_claim_tags(
                    response=record["candidate_response"], claims=claims
                ),
                "silver_claims": claims,
                **record_usage,
            }
        )

    return rows
