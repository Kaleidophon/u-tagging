"""
Estimate the single-request latency of every step of the tagging experiments.

The latencies the results record do not compare with each other: a call sent through a
provider's Batch API carries its job's time shared out over the job's requests, and a
local model's call the time of its whole batch. This script times every step afresh,
the same way for every approach, fits a model of those times, and applies it to every
step of every results line:

1. Measure. For every dataset and target model, --num-instances items are drawn at
   random (--seed) from those the direct baseline, self_reflection and u_tagging all
   have results for. Of each, every step is sent again with the model and the prompt
   the results name, without a Batch API, one item at a time:

       candidate_response       the direct baseline's call, which wrote the candidate
                                response
       samples                  --num-samples stochastic samples sent at once: an API
                                model's as as many concurrent requests, a local
                                model's as one batch; timed from the first sent to the
                                last returned, and kept with "num_parallel", the number
                                sent at once, and the latency and output tokens of
                                every sample
       claim_extraction         the aggregation prompt over the item's stored samples
       summary                  the summary prompt of the item's stored belief state
       candidate_claims         u_choice's extraction of the candidate response's claims
       self_reflection_tagging  the tagging calls, the first three by the tagging model
       u_tagging_tagging        of the results; u_choice's model reasons as little as
       u_choice_tagging         it can, and a local model's tagging is constrained to
       amortized_tagging        the candidate response, as run_tagging_experiments.py
                                sends them

   The amortized call goes to the untuned student, AMORTIZED_STUDENT: its LoRA adapter
   is merged into the same weights, so a token costs it as much. Every measurement is
   cached in <output-dir>/latency/latency_measurements.jsonl by dataset, target model,
   item and step, so that a later run sends only what is missing. A cached measurement
   without a "token_source" predates the usage counts: an API model's is measured again,
   as its tokens leave out hidden reasoning; a local model's, timed alone on the GPU, is
   kept, its tokens counted again with the model's own tokenizer for a step of
   REPRODUCED_STEPS, whose reply the results record as measured, and otherwise those
   cached for it, counted with tiktoken's o200k_base, as its "token_source"
   "encoding"; it is preferred over one taken from the results or
   predicted (--local-from-results), whose latency is that of a whole batch. --api-only
   leaves the local models' steps out, so that the API steps can be measured on one
   machine and the local ones later on a machine with a GPU, with the same cache file
   copied over.

   --local-from-results takes the local models' steps from the results instead of
   sending them: a step's latency is the one the results record, which is that of the
   whole batch of defaults.shared.BATCH_SIZE it ran in (the samples' that of their
   longest), and its tokens are the usage counts the results keep for it, or where they
   keep none, in results older than the counts, those of its prompt, without the chat
   template, and of its reply as the model's own tokenizer counts them, "token_source"
   "tokenizer". The amortized call is predicted instead: by a linear fit, over the drawn
   items, of the student's own recorded tagging calls as a target
   model (self_reflection's and u_tagging's, both decoded under the constraint of the
   candidate response like the amortized call), on their dataset, input tokens and
   output tokens, applied to the amortized call's input tokens and the output tokens of
   the response the amortized student wrote for the item. Such measurements carry
   their "source", "results" or "predicted".

2. Fit. Per step, a linear model by least squares over every dataset and model:

       latency_ms ≈ intercept[dataset] + offset[model]
                    + ms_per_input_token[model] · input_tokens
                    + ms_per_output_token[model] · output_tokens

   Input and output tokens are the call's usage counts, as its provider or the local
   model reports them, hidden reasoning included in the output; for the samples those
   of their longest sample, which the last to return is likely to be. A call that
   reports no usage counts fails, and a later run sends it again. The first model in
   alphabetical order has offset 0. Every fit is printed
   with its R², mean absolute error and number of calls, and saved to
   <output-dir>/latency/latency_fits.json.

3. Apply. Every step of every line of every results file of the run gains its latency
   for a single request under "latencies_ms_est", "samples" as one number, the time of
   all of them sent at once. A local model's step on an item it was timed on alone
   keeps that timing: the candidate response and the samples in every line, and a
   tagging call in the file it was timed from (direct's, self_reflection's, the main
   u_tagging and u_choice files' and the amortized student's trained on the dataset
   alone). Every other step, the API models' and those of the local models' items not
   timed, is estimated: the fit of the step for the line's dataset and the model making
   the call, clipped at 0, on the usage counts the line keeps for the step. A local
   model's step without them, in a line older than the counts, is counted with the
   model's own tokenizer over its prompt and reply; an API model's keeps its measured
   latency. All of these are reported per model. The tagging context ablations
   (context_claims, context_samples) take the fits of u_tagging's and u_choice's
   tagging, from which their prompts differ in their input tokens alone. A step without
   a fit keeps its measured latency and is reported, as is sample_ngram's tagging,
   which calls no model.
   present_tagging_results.py plots these in place of the measured ones.

--record-api-steps does none of these, but records in the results what the results of
the local target models lack: the API models' steps of their lines, API_STEPS, made
through the Batch API, which kept neither a single call's latency nor its usage. Each
step of every item is sent again alone, live, on the inputs its line kept (the claim
extraction on the line's samples, the summary on its claims, the candidate claims on
its candidate response), cached in <output-dir>/latency/api_step_calls.jsonl, and its
latency and usage counts written into every line of the item holding the step, under
"latencies_ms", "num_input_tokens" and "num_output_tokens". What the calls reply is
not kept: the lines keep the claims and summaries they were scored on.

The API calls run on the API keys of secret.py, --num-workers items at once; the local
models' run one item at a time on the GPU, one model loaded at a time.

Example usage:
    python -m scripts.estimate_tagging_latencies --api-only --dry-run
    python -m scripts.estimate_tagging_latencies --api-only
    python -m scripts.estimate_tagging_latencies --local-backend vllm
    python -m scripts.estimate_tagging_latencies --local-from-results
    python -m scripts.estimate_tagging_latencies --record-api-steps --dry-run
"""

# STD
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import glob
import json
import os
import random
import sys
import time

# EXT
import numpy as np
from tqdm import tqdm

# PROJECT
from src.belief_state.aggregation import build_aggregation_prompt
from src.belief_state.base import BeliefState
from src.client import get_client
import src.defaults as defaults
from src.api_keys import import_secrets
from src.prompts import (
    AMORTIZED_TAGGING_SYSTEM_PROMPT,
    AMORTIZED_TAGGING_USER_PROMPT,
    CANDIDATE_CLAIM_EXTRACTION_PROMPT,
    CHOICE_TAGGING_SYSTEM_PROMPTS,
    DIRECT_TAGGING_SYSTEM_PROMPT,
    SELF_REFLECTION_TAGGING_SYSTEM_PROMPT,
    U_TAGGING_SYSTEM_PROMPTS,
    U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING,
)
from src.tagging.evaluation import get_candidate_response
from src.tagging.results import (
    AMORTIZED_STUDENT,
    DATASETS,
    approach_file_stem,
    count_tokens,
    provider_of,
    run_suffix,
    step_model,
)
from src.jsonl import read_cache, read_jsonl, write_jsonl

# The measured steps whose name differs from that of the results' tagging step, by the
# approach a results file holds; the direct baseline's tagging call is the candidate
# response's
TAGGING_STEPS = {
    "direct": "candidate_response",
    "self_reflection": "self_reflection_tagging",
    "u_tagging": "u_tagging_tagging",
    "u_choice": "u_choice_tagging",
    "amortized": "amortized_tagging",
}
# The measured steps of a local model whose reply a measurement writes again as the
# results recorded it, decoded under the constraint of the candidate response: a GPU
# measurement cached with o200k_base's counts has its tokens counted again on the
# recorded reply with the model's own tokenizer. A sampled step's measured reply differs
# from the recorded one, and keeps its cached counts
REPRODUCED_STEPS = {
    "self_reflection_tagging",
    "u_tagging_tagging",
    "u_choice_tagging",
    "amortized_tagging",
}
# The steps of a local target model's lines that an API model makes, which
# --record-api-steps sends again for every item to record their latency and usage
API_STEPS = ("claim_extraction", "summary", "candidate_claims")
# Tukey's fence on a fit's residuals, per step and model: a call whose residual lies
# beyond the quartiles by more than this many interquartile ranges is an outlier
TUKEY_FENCE_IQRS = 3.0
# The tagging context the main u_tagging and u_choice results decide from
TAGGING_CONTEXT = "summary"
# The amortized student as a Hugging Face identifier
AMORTIZED_STUDENT_IDENTIFIER = AMORTIZED_STUDENT.replace("_", "/", 1)


def approach_of(file_name: str) -> str | None:
    """The approach whose tagging a results file holds, by its name.

    Parameters
    ----------
    file_name: str
        Name of a file of a run's scored/ directory.

    Returns
    -------
    str | None
        A key of TAGGING_STEPS; None for sample_ngram, whose tagging calls no model.
        The context ablations count as u_tagging, or u_choice for their "_choice" files.
    """
    stem = file_name.removesuffix(".jsonl")
    if stem in ("direct", "self_reflection"):
        return stem
    if stem == "sample_ngram":
        return None
    if "_amortized_" in stem:
        return "amortized"
    return "u_choice" if stem.endswith("_choice") else "u_tagging"


def recorded_usage(record: dict, step: str) -> tuple[int | None, int | None]:
    """The usage counts a results line keeps for one of its steps.

    Parameters
    ----------
    record: dict
        Results line, with "num_input_tokens" and "num_output_tokens" by step as
        run_tagging_experiments.py writes them, or without them.
    step: str
        Step of the line, a key of its "latencies_ms".

    Returns
    -------
    tuple[int | None, int | None]
        The tokens of the step's prompt and of its reply, hidden reasoning included; for
        the samples, a list per sample, the first sample's prompt and the longest
        sample's reply. Both None unless every call of the step has both counted.
    """
    counts = []
    for field in ("num_input_tokens", "num_output_tokens"):
        value = (record.get(field) or {}).get(step)
        if isinstance(value, list):
            value = (
                None
                if not value or None in value
                else (value[0] if field == "num_input_tokens" else max(value))
            )
        counts.append(value)
    if None in counts:
        return None, None
    return counts[0], counts[1]


def belief_state_texts(record: dict) -> dict[str, tuple[str, str]]:
    """The prompt and the reply of the claim extraction and the summary of a results line.

    Parameters
    ----------
    record: dict
        Results line with "samples", "belief_state_claims", "summary" and
        "summary_style".

    Returns
    -------
    dict[str, tuple[str, str]]
        By "claim_extraction" and "summary", the prompt the call was sent and the
        reply it gave. The claim extraction's reply is rebuilt from the claims, one
        line per claim with the numbers of the samples supporting it, as
        AGGREGATION_PROMPT asks for it, since the raw reply is not kept.
    """
    belief_state = BeliefState.from_record(
        record={
            "query": record["prompt"],
            "samples": record["samples"],
            "claims": record["belief_state_claims"],
            "summary": record["summary"],
        }
    )
    stochastic = [sample for sample in belief_state.samples if not sample.is_candidate]
    reply = "CLAIMS:\n" + "\n".join(
        ",".join(str(index + 1) for index in claim.supporting_sample_indices)
        + f" | {claim.text}"
        for claim in belief_state.claims
    )
    return {
        "claim_extraction": (
            build_aggregation_prompt(query=belief_state.query, stochastic=stochastic),
            reply,
        ),
        "summary": (
            belief_state.build_summary_prompt(record["summary_style"]),
            belief_state.summary or "",
        ),
    }


def u_tagging_system_prompt(model_identifier: str) -> str:
    """The system prompt u_tagging's tagging call is sent with.

    Parameters
    ----------
    model_identifier: str
        Tagging model.

    Returns
    -------
    str
        The prompt for TAGGING_CONTEXT, without written reasoning for the models of
        defaults.shared.TAGGING_MODELS_WITHOUT_WRITTEN_REASONING, as
        run_tagging_experiments.py chooses it.
    """
    prompts = (
        U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING
        if model_identifier.startswith(
            defaults.shared.TAGGING_MODELS_WITHOUT_WRITTEN_REASONING
        )
        else U_TAGGING_SYSTEM_PROMPTS
    )
    return prompts[TAGGING_CONTEXT]


def find_results(
    output_dir: str, run_name: str, models: list[str] | None
) -> dict[tuple[str, str], str]:
    """Find the scored results directory of every dataset and target model.

    Parameters
    ----------
    output_dir: str
        Results root of run_tagging_experiments.py.
    run_name: str
        Directory of the run within a model's directory.
    models: list[str] | None
        Target models, as their results directories are named; None takes every one.

    Returns
    -------
    dict[tuple[str, str], str]
        By (dataset, target model directory), its scored/ directory, for those holding
        the direct baseline's results.
    """
    directories = {}
    for dataset in DATASETS:
        dataset_dir = os.path.join(output_dir, "items", dataset)
        if not os.path.isdir(dataset_dir):
            continue
        for model in sorted(models or os.listdir(dataset_dir)):
            scored_dir = os.path.join(dataset_dir, model, run_name, "scored")
            if os.path.exists(os.path.join(scored_dir, "direct.jsonl")):
                directories[dataset, model] = scored_dir
    return directories


def plan_requests(
    directories: dict[tuple[str, str], str],
    summary_style: str,
    num_instances: int,
    num_samples: int,
    temperature: float,
    tagging_max_tokens: int,
    local_backend: str,
    seed: int,
    measured_prompts: dict[tuple[str, str], set[str]],
) -> list[dict]:
    """Choose the items to measure and build every step's request for each.

    A dataset and target model with measurements keeps the items they are of, so that
    a run over other --models measures the same items; one without draws its items
    with a generator of its own, seeded by the seed, the dataset and the target model.

    Parameters
    ----------
    directories: dict[tuple[str, str], str]
        Scored results directory per dataset and target model, as find_results() finds
        them.
    summary_style: str
        Summary style of the u_tagging and u_choice results, the suffix of their files.
    num_instances: int
        Items drawn per dataset and target model.
    num_samples: int
        Stochastic samples sent at once for the samples step.
    temperature: float
        Temperature of the stochastic samples.
    tagging_max_tokens: int
        Token cap of a tagging call and of the candidate response.
    local_backend: str
        Backend of the local models, on which self_reflection's tagging is constrained
        only with "transformers", as in the experiments.
    seed: int
        Seed of the draws.
    measured_prompts: dict[tuple[str, str], set[str]]
        By (dataset, target model directory), the items the cache holds measurements
        of.

    Returns
    -------
    list[dict]
        One request per step and item: its "dataset", "target", "prompt", "step",
        "model_identifier", "system", "user_prompt", "temperature", "max_tokens",
        "reasoning" (whether the model reasons as it does by default), "constrain_to"
        (the candidate response a local model's tagging is held to, or None),
        "recorded" (the latency, the reply and the usage counts, as recorded_usage()
        gives them, the results keep for a step a local model can make, the latency None
        for the amortized call, or None), and for the samples step its "num_samples".
    """
    requests = []
    for (dataset, target), scored_dir in directories.items():

        def _records(name: str) -> dict[str, dict]:
            path = os.path.join(scored_dir, name)
            if not os.path.exists(path):
                return {}
            return {record["prompt"]: record for record in read_jsonl(path)}

        direct = _records(name="direct.jsonl")
        self_reflection = _records(name="self_reflection.jsonl")
        u_tagging = _records(
            name=approach_file_stem(
                method="u_tagging", model=target, summary_style=summary_style
            )
            + ".jsonl"
        )
        u_choice = _records(
            name=approach_file_stem(
                method="u_choice", model=target, summary_style=summary_style
            )
            + ".jsonl"
        )
        # The student trained on this dataset alone
        amortized = _records(
            name=approach_file_stem(
                method="amortized",
                model=target,
                summary_style=summary_style,
                train_datasets=(dataset,),
            )
            + ".jsonl"
        )
        prompts = sorted(set(direct) & set(self_reflection) & set(u_tagging))
        drawn = sorted(measured_prompts.get((dataset, target), set()) & set(prompts))
        if not drawn:
            drawn = random.Random(f"{seed}:{dataset}:{target}").sample(
                prompts, min(num_instances, len(prompts))
            )
        for prompt in drawn:
            item = {"dataset": dataset, "target": target, "prompt": prompt}
            line = u_tagging[prompt]
            candidate_response = get_candidate_response(record=line)
            target_model = line["target_model_identifier"]
            # Shared by every request; a step overrides what differs
            base = item | {
                "system": None,
                "temperature": 0.0,
                "max_tokens": tagging_max_tokens,
                "reasoning": True,
                "constrain_to": None,
                "recorded": None,
            }
            texts = belief_state_texts(record=line)
            longest_sample = max(
                (
                    sample["text"]
                    for sample in line["samples"]
                    if not sample["is_candidate"]
                ),
                key=len,
                default="",
            )
            requests += [
                base
                | {
                    "step": "candidate_response",
                    "model_identifier": target_model,
                    "system": DIRECT_TAGGING_SYSTEM_PROMPT
                    + defaults.u_tagging.DIRECT_TAGGING_PROMPT_ADDITIONS.get(
                        target_model, ""
                    ),
                    "user_prompt": direct[prompt]["user_prompt"],
                    "recorded": (
                        direct[prompt]["latencies_ms"]["tagging"],
                        direct[prompt]["reasoning"] + direct[prompt]["response"],
                        recorded_usage(record=direct[prompt], step="tagging"),
                    ),
                },
                base
                | {
                    "step": "samples",
                    "model_identifier": target_model,
                    "system": defaults.shared.TARGET_SYSTEM_PROMPTS.get(target_model),
                    "user_prompt": prompt,
                    "temperature": temperature,
                    "max_tokens": defaults.shared.MAX_TOKENS,
                    "num_samples": num_samples,
                    "recorded": (
                        max(line["latencies_ms"]["samples"]),
                        longest_sample,
                        recorded_usage(record=line, step="samples"),
                    ),
                },
                base
                | {
                    "step": "claim_extraction",
                    "model_identifier": line["extraction_model_identifier"],
                    "user_prompt": texts["claim_extraction"][0],
                    "max_tokens": defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS,
                },
                base
                | {
                    "step": "summary",
                    "model_identifier": line["summary_model_identifier"],
                    "user_prompt": texts["summary"][0],
                    "max_tokens": defaults.u_tagging.SUMMARY_MAX_TOKENS,
                },
                base
                | {
                    "step": "self_reflection_tagging",
                    "model_identifier": self_reflection[prompt][
                        "tagging_model_identifier"
                    ],
                    "system": SELF_REFLECTION_TAGGING_SYSTEM_PROMPT,
                    "user_prompt": self_reflection[prompt]["user_prompt"],
                    "constrain_to": candidate_response
                    if provider_of(model_identifier=target_model) == "huggingface"
                    and local_backend == "transformers"
                    else None,
                    "recorded": (
                        self_reflection[prompt]["latencies_ms"]["tagging"],
                        self_reflection[prompt]["reasoning"]
                        + self_reflection[prompt]["response"],
                        recorded_usage(record=self_reflection[prompt], step="tagging"),
                    ),
                },
                base
                | {
                    "step": "u_tagging_tagging",
                    "model_identifier": line["tagging_model_identifier"],
                    "system": u_tagging_system_prompt(
                        model_identifier=line["tagging_model_identifier"]
                    ),
                    "user_prompt": line["user_prompt"],
                    "constrain_to": candidate_response
                    if provider_of(model_identifier=line["tagging_model_identifier"])
                    == "huggingface"
                    else None,
                    "recorded": (
                        line["latencies_ms"]["tagging"],
                        line["reasoning"] + line["response"],
                        recorded_usage(record=line, step="tagging"),
                    ),
                },
            ]
            choice = u_choice.get(prompt)
            if choice is not None:
                requests += [
                    base
                    | {
                        "step": "candidate_claims",
                        "model_identifier": step_model(
                            record=choice, step="candidate_claims"
                        ),
                        "user_prompt": CANDIDATE_CLAIM_EXTRACTION_PROMPT.format(
                            query=prompt, response=candidate_response
                        ),
                        "max_tokens": defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS,
                        # For a local candidate claims model: its reply rebuilt from
                        # the claims located in the candidate response
                        "recorded": (
                            choice["latencies_ms"].get("candidate_claims"),
                            "CLAIMS:\n"
                            + "\n".join(
                                f"{claim['quote']} | {claim['text']}"
                                for claim in choice["candidate_claims"]
                            ),
                            recorded_usage(record=choice, step="candidate_claims"),
                        ),
                    },
                    base
                    | {
                        "step": "u_choice_tagging",
                        "model_identifier": choice["tagging_model_identifier"],
                        "system": CHOICE_TAGGING_SYSTEM_PROMPTS[TAGGING_CONTEXT],
                        "user_prompt": choice["user_prompt"],
                        "reasoning": False,
                        "recorded": (
                            choice["latencies_ms"]["tagging"],
                            choice["choices"],
                            recorded_usage(record=choice, step="tagging"),
                        ),
                    },
                ]
            if prompt in amortized:
                requests.append(
                    base
                    | {
                        "step": "amortized_tagging",
                        "model_identifier": AMORTIZED_STUDENT_IDENTIFIER,
                        "system": AMORTIZED_TAGGING_SYSTEM_PROMPT,
                        "user_prompt": AMORTIZED_TAGGING_USER_PROMPT.format(
                            query=prompt, original_response=candidate_response
                        ),
                        "constrain_to": candidate_response,
                        # Predicted from the student's other calls, not read
                        "recorded": (
                            None,
                            amortized[prompt]["response"],
                            recorded_usage(record=amortized[prompt], step="tagging"),
                        ),
                    }
                )
    return requests


def send_request(request: dict, client) -> dict:
    """Send one step's request, and time it.

    Parameters
    ----------
    request: dict
        Request, as plan_requests() builds it.
    client: LLMClient
        Client of the request's model, without a Batch API.

    Returns
    -------
    dict
        The request's "dataset", "target", "prompt", "step" and "model_identifier",
        with its "latency_ms", "num_parallel", "num_input_tokens" and
        "num_output_tokens" as the call's usage counts them, hidden reasoning included,
        its "token_source", "usage", and for the samples step the
        "sample_latencies_ms" and "sample_num_output_tokens" of every sample.

    Raises
    ------
    ValueError
        If a call reports no usage counts, which leaves its tokens unknown.
    """
    messages = [{"role": "user", "content": request["user_prompt"]}]
    shared = {
        "model_identifier": request["model_identifier"],
        "temperature": request["temperature"],
        "max_tokens": request["max_tokens"],
        "system": request["system"],
    }
    measurement = {
        key: request[key]
        for key in ("dataset", "target", "prompt", "step", "model_identifier")
    } | {"token_source": "usage"}
    start = time.perf_counter()
    if request["step"] == "samples":
        if provider_of(model_identifier=request["model_identifier"]) == "huggingface":
            results = client.sample_batch(
                messages=messages, n=request["num_samples"], **shared
            )
        else:
            with ThreadPoolExecutor(max_workers=request["num_samples"]) as executor:
                results = list(
                    executor.map(
                        lambda _: client.complete(messages=messages, **shared),
                        range(request["num_samples"]),
                    )
                )
    else:
        results = client.complete_batch(
            messages=[messages],
            **shared,
            # Only the local client can constrain its decoding
            **(
                {"constrain_to": [request["constrain_to"]]}
                if request["constrain_to"] is not None
                else {}
            ),
        )
    latency_ms = (time.perf_counter() - start) * 1000
    if any(
        result.num_input_tokens is None or result.num_output_tokens is None
        for result in results
    ):
        raise ValueError(
            f"{request['model_identifier']} reported no usage counts for "
            f"{request['step']}"
        )
    if request["step"] != "samples":
        return measurement | {
            "latency_ms": latency_ms,
            "num_parallel": 1,
            "num_input_tokens": results[0].num_input_tokens,
            "num_output_tokens": results[0].num_output_tokens,
        }
    sample_tokens = [result.num_output_tokens for result in results]
    return measurement | {
        "latency_ms": latency_ms,
        "num_parallel": request["num_samples"],
        "num_input_tokens": results[0].num_input_tokens,
        "num_output_tokens": max(sample_tokens),
        "sample_latencies_ms": [result.latency_ms for result in results],
        "sample_num_output_tokens": sample_tokens,
    }


def measure(
    requests: list[dict],
    cache_path: str,
    api_only: bool,
    local_from_results: bool,
    local_backend: str,
    num_workers: int,
    dry_run: bool,
) -> list[dict]:
    """Send the requests missing from the cache, and return every measurement.

    Parameters
    ----------
    requests: list[dict]
        Requests to measure, as plan_requests() builds them.
    cache_path: str
        JSONL the measurements are cached in, appended to as each request returns.
    api_only: bool
        Whether to leave out the requests of local models.
    local_from_results: bool
        Whether to take the local models' steps from the results rather than send
        them, the amortized call predicted from the student's recorded tagging calls.
    local_backend: str
        Engine that runs the local models: "transformers" or "vllm".
    num_workers: int
        API requests sent at once.
    dry_run: bool
        Whether to only report the requests that would be sent, and send none.

    Returns
    -------
    list[dict]
        Every measurement in the cache, those taken now included; a request that failed
        is left out.
    """

    def _key(entry: dict) -> tuple:
        return entry["dataset"], entry["target"], entry["prompt"], entry["step"]

    def _rank(entry: dict) -> int | None:
        """How much a cached entry of a request is trusted: 0 most, None not at all.

        Parameters
        ----------
        entry: dict
            Cached measurement.

        Returns
        -------
        int | None
            0 for a call timed with its usage counts (one with a "token_source");
            1 for a local model's call timed alone on the GPU without them, whose
            latency holds and whose tokens are o200k_base's, as cached, unless
            REPRODUCED_STEPS has them counted again; 2 for one taken from the results,
            the time of its whole batch, or predicted; None for an API call cached
            without usage counts, whose tokens leave out hidden reasoning.
        """
        if entry.get("source") in ("results", "predicted"):
            return 2
        if "token_source" in entry:
            return 0
        if provider_of(model_identifier=entry["model_identifier"]) == "huggingface":
            return 1
        return None

    # Per request its most trusted cached entry, and of those of one rank the last; a
    # request whose entries are all untrusted is taken again
    ranked = read_cache(
        path=cache_path, key=lambda entry: (*_key(entry=entry), _rank(entry=entry))
    )
    cached = {}
    for (*key, rank), entry in sorted(
        (item for item in ranked.items() if item[0][-1] is not None),
        key=lambda item: -item[0][-1],
    ):
        cached[tuple(key)] = entry | ({"token_source": "encoding"} if rank == 1 else {})
    # A GPU measurement of a step whose reply the results record as it was measured,
    # counted again with the model's own tokenizer, as the results' steps are
    requests_by_key = {_key(entry=request): request for request in requests}
    for key, entry in cached.items():
        request = requests_by_key.get(key)
        if (
            entry["token_source"] == "encoding"
            and entry["step"] in REPRODUCED_STEPS
            and request is not None
            and request["recorded"] is not None
        ):
            cached[key] = entry | {
                "num_input_tokens": count_tokens(
                    model_identifier=request["model_identifier"],
                    texts=[(request["system"] or "") + request["user_prompt"]],
                ),
                "num_output_tokens": count_tokens(
                    model_identifier=request["model_identifier"],
                    texts=[request["recorded"][1]],
                ),
                "token_source": "tokenizer",
            }
    pending = [request for request in requests if _key(entry=request) not in cached]
    api_pending = [
        request
        for request in pending
        if provider_of(model_identifier=request["model_identifier"]) != "huggingface"
    ]
    local_pending = (
        []
        if api_only
        else [
            request
            for request in pending
            if provider_of(model_identifier=request["model_identifier"])
            == "huggingface"
        ]
    )
    sent = api_pending + ([] if local_from_results else local_pending)
    print(
        f"{len(requests) - len(pending)} of {len(requests)} request(s) cached in "
        f"'{cache_path}'; {len(sent)} to send"
        + (
            f", {len(local_pending)} local one(s) taken from the results"
            if local_from_results
            else ""
        )
        + "."
    )
    counts = {}
    for request in sent:
        key = (request["model_identifier"], request["step"])
        # The samples step sends its prompt once per sample
        counts[key] = counts.get(key, 0) + request.get("num_samples", 1)
    for (model, step), num_calls in sorted(counts.items()):
        print(f"  {model} · {step}: {num_calls} call(s)")
    if dry_run or not (api_pending or local_pending):
        return list(cached.values())

    measurements = dict(cached)
    errors = []

    def _store(entry: dict) -> None:
        write_jsonl(path=cache_path, rows=[entry], mode="a")
        measurements[_key(entry=entry)] = entry

    # The API requests, --num-workers items at once, a client per provider and whether
    # its model reasons as it does by default
    secrets = import_secrets() if api_pending else {}
    clients = {
        (provider, reasoning): get_client(
            provider=provider,
            api_key=secrets[f"{provider.upper()}_API_KEY"],
            use_batch_api=False,
            reasoning=reasoning,
        )
        for provider, reasoning in {
            (
                provider_of(model_identifier=request["model_identifier"]),
                request["reasoning"],
            )
            for request in api_pending
        }
    }
    with ThreadPoolExecutor(max_workers=num_workers) as executor:
        futures = {
            executor.submit(
                send_request,
                request=request,
                client=clients[
                    provider_of(model_identifier=request["model_identifier"]),
                    request["reasoning"],
                ],
            ): request
            for request in api_pending
        }
        for future in tqdm(
            as_completed(futures), total=len(futures), desc="API", unit="request"
        ):
            request = futures[future]
            try:
                entry = future.result()
            except Exception as error:
                errors.append(error)
                print(f"  {request['dataset']} · {request['step']} failed: {error!r}")
                continue
            # Written from this thread alone, as each request returns
            _store(entry=entry)

    if local_from_results:
        # Every local step but the amortized call as the results record it, then the
        # amortized call predicted from the student's recorded tagging calls
        for request in local_pending:
            latency_ms, reply, (num_input_tokens, num_output_tokens) = request[
                "recorded"
            ]
            if latency_ms is None:
                continue
            # A results line without usage counts is counted with the model's own
            # tokenizer, over the prompt without its chat template
            counted = num_input_tokens is not None
            if not counted:
                num_input_tokens = count_tokens(
                    model_identifier=request["model_identifier"],
                    texts=[(request["system"] or "") + request["user_prompt"]],
                )
                num_output_tokens = count_tokens(
                    model_identifier=request["model_identifier"], texts=[reply]
                )
            _store(
                entry={
                    key: request[key]
                    for key in (
                        "dataset",
                        "target",
                        "prompt",
                        "step",
                        "model_identifier",
                    )
                }
                | {
                    "num_input_tokens": num_input_tokens,
                    "num_output_tokens": num_output_tokens,
                    "token_source": "usage" if counted else "tokenizer",
                    "latency_ms": latency_ms,
                    "num_parallel": defaults.shared.BATCH_SIZE,
                    "source": "results",
                }
            )
        reference = [
            entry
            for entry in measurements.values()
            if entry["model_identifier"] == AMORTIZED_STUDENT_IDENTIFIER
            and entry["step"] in ("self_reflection_tagging", "u_tagging_tagging")
        ]
        amortized_pending = [
            request
            for request in local_pending
            if request["step"] == "amortized_tagging"
        ]
        if amortized_pending and not reference:
            print(
                f"No recorded tagging call of {AMORTIZED_STUDENT_IDENTIFIER} to predict "
                "the amortized call from: include its results (--models)."
            )
        elif amortized_pending:
            # Per dataset its intercept, then the input and output tokens in thousands
            datasets = sorted({entry["dataset"] for entry in reference})
            coefficients, *_ = np.linalg.lstsq(
                np.array(
                    [
                        [float(entry["dataset"] == dataset) for dataset in datasets]
                        + [
                            entry["num_input_tokens"] / 1000,
                            entry["num_output_tokens"] / 1000,
                        ]
                        for entry in reference
                    ]
                ),
                np.array([entry["latency_ms"] for entry in reference]),
                rcond=None,
            )
            print(
                f"Amortized call predicted from {len(reference)} recorded tagging "
                f"call(s) of {AMORTIZED_STUDENT_IDENTIFIER}: "
                + " · ".join(
                    f"{dataset} {value:.0f} ms"
                    for dataset, value in zip(datasets, coefficients)
                )
                + f", {coefficients[-2] / 1000:.3f} ms per input and "
                f"{coefficients[-1] / 1000:.2f} ms per output token."
            )
            for request in amortized_pending:
                _, reply, (num_input_tokens, num_output_tokens) = request["recorded"]
                counted = num_input_tokens is not None
                if not counted:
                    num_input_tokens = count_tokens(
                        model_identifier=request["model_identifier"],
                        texts=[(request["system"] or "") + request["user_prompt"]],
                    )
                    num_output_tokens = count_tokens(
                        model_identifier=request["model_identifier"], texts=[reply]
                    )
                _store(
                    entry={
                        key: request[key]
                        for key in (
                            "dataset",
                            "target",
                            "prompt",
                            "step",
                            "model_identifier",
                        )
                    }
                    | {
                        "num_input_tokens": num_input_tokens,
                        "num_output_tokens": num_output_tokens,
                        "token_source": "usage" if counted else "tokenizer",
                        "latency_ms": max(
                            float(
                                coefficients[datasets.index(request["dataset"])]
                                + coefficients[-2] * num_input_tokens / 1000
                                + coefficients[-1] * num_output_tokens / 1000
                            ),
                            0.0,
                        ),
                        "num_parallel": defaults.shared.BATCH_SIZE,
                        "source": "predicted",
                    }
                )
    else:
        # The local requests, one at a time, one model on the GPU at a time
        for model in sorted({request["model_identifier"] for request in local_pending}):
            client = get_client(
                provider="huggingface",
                model_identifier=model,
                local_backend=local_backend,
            )
            for request in tqdm(
                [r for r in local_pending if r["model_identifier"] == model],
                desc=model,
                unit="request",
            ):
                try:
                    entry = send_request(request=request, client=client)
                except Exception as error:
                    errors.append(error)
                    print(
                        f"  {request['dataset']} · {request['step']} failed: {error!r}"
                    )
                    continue
                _store(entry=entry)
            client.release()

    if errors:
        print(f"{len(errors)} request(s) failed; a later run sends them again.")
    return list(measurements.values())


def fit_latencies(measurements: list[dict]) -> dict[str, dict]:
    """Fit the single-request latency of every step, over all datasets and models.

    A step is fitted by least squares, and once more without its outliers: the calls
    whose residual of the first fit lies outside Tukey's fence of its model's
    residuals, beyond the quartiles by TUKEY_FENCE_IQRS interquartile ranges. Each
    measurement gets "is_outlier" accordingly.

    Parameters
    ----------
    measurements: list[dict]
        Measured requests, as measure() returns them.

    Returns
    -------
    dict[str, dict]
        By step, the fit's "ms_per_input_token" and "ms_per_output_token" by model, its
        "dataset_intercepts_ms" by dataset and "model_offsets_ms" by model, the first
        model in alphabetical order at 0, its "r2" and "mae_ms" on the requests it was
        fitted on, their "num_calls", and "num_outliers", the calls left out. A step
        with fewer measurements than its fit has coefficients is left out.
    """
    groups = {}
    for entry in measurements:
        groups.setdefault(entry["step"], []).append(entry)
    fits = {}
    for step, entries in sorted(groups.items()):
        datasets = sorted({entry["dataset"] for entry in entries})
        models = sorted({entry["model_identifier"] for entry in entries})
        # Per model, its input and output tokens in thousands, so that their weights are
        # of the size of the intercepts', and 0 for the requests of every other model;
        # then a column per dataset, its intercept, and per model but the first, its
        # offset from the first model's
        features = np.array(
            [
                [
                    entry[field] / 1000 * (entry["model_identifier"] == model)
                    for model in models
                    for field in ("num_input_tokens", "num_output_tokens")
                ]
                + [float(entry["dataset"] == dataset) for dataset in datasets]
                + [float(entry["model_identifier"] == model) for model in models[1:]]
                for entry in entries
            ]
        )
        if len(entries) < features.shape[1]:
            print(f"  {step}: only {len(entries)} measurement(s), not fitted")
            continue
        latencies = np.array([entry["latency_ms"] for entry in entries])
        coefficients, *_ = np.linalg.lstsq(features, latencies, rcond=None)
        residuals = latencies - features @ coefficients
        # Tukey's fence on the residuals of each model's calls, applied once; the fit
        # is then made again on the calls within it
        is_outlier = np.zeros(len(entries), dtype=bool)
        for model in models:
            of_model = np.array(
                [entry["model_identifier"] == model for entry in entries]
            )
            q1, q3 = np.percentile(residuals[of_model], [25, 75])
            reach = TUKEY_FENCE_IQRS * (q3 - q1)
            is_outlier |= of_model & (
                (residuals < q1 - reach) | (residuals > q3 + reach)
            )
        for entry, outlier in zip(entries, is_outlier):
            entry["is_outlier"] = bool(outlier)
        features, latencies = features[~is_outlier], latencies[~is_outlier]
        coefficients, *_ = np.linalg.lstsq(features, latencies, rcond=None)
        residuals = latencies - features @ coefficients
        total = np.sum((latencies - latencies.mean()) ** 2)
        num_slopes = 2 * len(models)
        fits[step] = {
            "ms_per_input_token": {
                model: float(coefficient) / 1000
                for model, coefficient in zip(models, coefficients[0:num_slopes:2])
            },
            "ms_per_output_token": {
                model: float(coefficient) / 1000
                for model, coefficient in zip(models, coefficients[1:num_slopes:2])
            },
            "dataset_intercepts_ms": {
                dataset: float(coefficient)
                for dataset, coefficient in zip(
                    datasets, coefficients[num_slopes : num_slopes + len(datasets)]
                )
            },
            "model_offsets_ms": {models[0]: 0.0}
            | {
                model: float(coefficient)
                for model, coefficient in zip(
                    models[1:], coefficients[num_slopes + len(datasets) :]
                )
            },
            "r2": float(1 - np.sum(residuals**2) / total) if total else float("nan"),
            "mae_ms": float(np.mean(np.abs(residuals))),
            "num_calls": len(latencies),
            "num_outliers": int(is_outlier.sum()),
        }
    return fits


def estimate_latency(
    fit: dict, dataset: str, model: str, num_input_tokens: int, num_output_tokens: int
) -> float:
    """A step's single-request latency as its fit predicts it, clipped at 0.

    Parameters
    ----------
    fit: dict
        Fit of the step, as fit_latencies() returns it, with an intercept for the
        dataset and an offset for the model.
    dataset: str
        Dataset of the item.
    model: str
        Model making the call.
    num_input_tokens: int
        Tokens of the call's system and user prompt, counted as the fit's were.
    num_output_tokens: int
        Tokens of its reply, counted as the fit's were.

    Returns
    -------
    float
        Estimated milliseconds.
    """
    return max(
        fit["dataset_intercepts_ms"][dataset]
        + fit["model_offsets_ms"][model]
        + fit["ms_per_input_token"][model] * num_input_tokens
        + fit["ms_per_output_token"][model] * num_output_tokens,
        0.0,
    )


def apply_estimates(
    directories: dict[tuple[str, str], str],
    fits: dict[str, dict],
    measurements: list[dict],
    summary_style: str,
) -> None:
    """Write "latencies_ms_est" onto every line of every results file of the run.

    A local model's step on an item it was timed on alone (batch size 1; the samples
    sent at once) keeps that timing, unless it is an outlier of its step's fit: the candidate response and the samples in every
    line, as they are the same call in all of them, and a tagging call in the file it
    was timed from, the main u_tagging and u_choice files, self_reflection's, direct's
    and the amortized student's trained on the dataset alone. Every other step is
    estimated on the usage counts its line keeps. A local model's step without them,
    from a line older than the counts, is counted with the model's own tokenizer over
    its prompt and reply; an API model's keeps its measured latency. All three are
    reported per model.

    Parameters
    ----------
    directories: dict[tuple[str, str], str]
        Scored results directory per dataset and target model, as find_results() finds
        them.
    fits: dict[str, dict]
        Fits by step, as fit_latencies() returns them.
    measurements: list[dict]
        Measurements, as measure() returns them and fit_latencies() marks them; a local
        model's that were timed, not taken from the results or predicted, and are no
        outliers of their fit, are kept on their items.
    summary_style: str
        Summary style of the belief states of the main u_tagging and u_choice files.

    Returns
    -------
    None
    """
    # A local model's timed latency by dataset, target model, item and measured step
    timed = {
        (entry["dataset"], entry["target"], entry["prompt"], entry["step"]): entry[
            "latency_ms"
        ]
        for entry in measurements
        if provider_of(model_identifier=entry["model_identifier"]) == "huggingface"
        and entry.get("source") not in ("results", "predicted")
        and not entry.get("is_outlier")
    }
    for (dataset, target), scored_dir in directories.items():
        # The files whose tagging calls were timed, as plan_requests() reads them
        timed_files = {
            "direct.jsonl",
            "self_reflection.jsonl",
            *(
                approach_file_stem(
                    method=method, model=target, summary_style=summary_style
                )
                + ".jsonl"
                for method in ("u_tagging", "u_choice")
            ),
            approach_file_stem(
                method="amortized",
                model=target,
                summary_style=summary_style,
                train_datasets=(dataset,),
            )
            + ".jsonl",
        }
        direct_records = {
            record["prompt"]: record
            for record in read_jsonl(os.path.join(scored_dir, "direct.jsonl"))
        }
        unfitted = set()
        # By measured step and model, the calls without usage counts: counted with the
        # local model's tokenizer, or for an API model left at their measured latency
        num_tokenized, num_uncounted, num_timed = {}, {}, {}
        for path in sorted(glob.glob(os.path.join(scored_dir, "*.jsonl"))):
            approach = approach_of(file_name=os.path.basename(path))
            records = read_jsonl(path)
            for record in records:
                # For a step without usage counts, its prompt and its reply, the
                # samples' longest by characters
                texts = {}
                direct = direct_records.get(record["prompt"])
                if direct is not None:
                    texts["candidate_response"] = (
                        DIRECT_TAGGING_SYSTEM_PROMPT
                        + defaults.u_tagging.DIRECT_TAGGING_PROMPT_ADDITIONS.get(
                            direct["tagging_model_identifier"], ""
                        )
                        + direct["user_prompt"],
                        direct["reasoning"] + direct["response"],
                    )
                # The direct baseline's tagging call is the candidate response's
                if approach == "direct" and "candidate_response" in texts:
                    texts["tagging"] = texts["candidate_response"]
                if approach is not None and approach != "direct":
                    system = {
                        "self_reflection": SELF_REFLECTION_TAGGING_SYSTEM_PROMPT,
                        "u_tagging": u_tagging_system_prompt(
                            model_identifier=record["tagging_model_identifier"]
                        ),
                        "u_choice": CHOICE_TAGGING_SYSTEM_PROMPTS[TAGGING_CONTEXT],
                        "amortized": AMORTIZED_TAGGING_SYSTEM_PROMPT,
                    }[approach]
                    # u_choice's reply is its choices; the response is the candidate
                    # response tagged from them
                    texts["tagging"] = (
                        system + record["user_prompt"],
                        record["choices"]
                        if approach == "u_choice"
                        else record.get("reasoning", "") + record["response"],
                    )
                # The candidate claims extraction's reply, rebuilt from the claims
                # located in the candidate response
                if "candidate_claims" in record["latencies_ms"]:
                    texts["candidate_claims"] = (
                        CANDIDATE_CLAIM_EXTRACTION_PROMPT.format(
                            query=record["prompt"],
                            response=get_candidate_response(record=record),
                        ),
                        "CLAIMS:\n"
                        + "\n".join(
                            f"{claim['quote']} | {claim['text']}"
                            for claim in record["candidate_claims"]
                        ),
                    )
                if {"claim_extraction", "summary"} & set(record["latencies_ms"]):
                    texts |= belief_state_texts(record=record)
                if "samples" in record["latencies_ms"]:
                    target_model = record["target_model_identifier"]
                    texts["samples"] = (
                        (defaults.shared.TARGET_SYSTEM_PROMPTS.get(target_model) or "")
                        + record["prompt"],
                        max(
                            (
                                sample["text"]
                                for sample in record["samples"]
                                if not sample["is_candidate"]
                            ),
                            key=len,
                            default="",
                        ),
                    )

                estimates = {}
                for step, latency in record["latencies_ms"].items():
                    measured_step = (
                        TAGGING_STEPS.get(approach) if step == "tagging" else step
                    )
                    fit = fits.get(measured_step)
                    model = (
                        AMORTIZED_STUDENT_IDENTIFIER
                        if measured_step == "amortized_tagging"
                        else step_model(record=record, step=step)
                    )
                    latency_timed = (
                        timed.get((dataset, target, record["prompt"], measured_step))
                        if step != "tagging" or os.path.basename(path) in timed_files
                        else None
                    )
                    if latency_timed is not None:
                        estimates[step] = latency_timed
                        num_timed[measured_step, model] = (
                            num_timed.get((measured_step, model), 0) + 1
                        )
                        continue
                    if (
                        fit is None
                        or dataset not in fit["dataset_intercepts_ms"]
                        or model not in fit["model_offsets_ms"]
                    ):
                        if measured_step is not None:
                            unfitted.add((measured_step, model))
                        estimates[step] = latency
                        continue
                    num_input_tokens, num_output_tokens = recorded_usage(
                        record=record, step=step
                    )
                    if num_input_tokens is None and step in texts:
                        num_input_tokens = count_tokens(
                            model_identifier=model, texts=[texts[step][0]]
                        )
                        num_output_tokens = count_tokens(
                            model_identifier=model, texts=[texts[step][1]]
                        )
                        if num_input_tokens is not None:
                            num_tokenized[measured_step, model] = (
                                num_tokenized.get((measured_step, model), 0) + 1
                            )
                    if num_input_tokens is None:
                        num_uncounted[measured_step, model] = (
                            num_uncounted.get((measured_step, model), 0) + 1
                        )
                        estimates[step] = latency
                        continue
                    estimates[step] = estimate_latency(
                        fit=fit,
                        dataset=dataset,
                        model=model,
                        num_input_tokens=num_input_tokens,
                        num_output_tokens=num_output_tokens,
                    )
                record["latencies_ms_est"] = estimates
            write_jsonl(path=path, rows=records, mode="w")
        print(
            f"Wrote estimated latencies for {dataset} · {target}"
            + (
                " (no fit, measured kept: "
                + ", ".join(f"{step} of {model}" for step, model in sorted(unfitted))
                + ")"
                if unfitted
                else ""
            )
            + "".join(
                f"; {label}: "
                + ", ".join(
                    f"{step} of {model} ({count})"
                    for (step, model), count in sorted(counts.items())
                )
                for label, counts in (
                    ("timed alone, kept", num_timed),
                    (
                        "without usage counts, counted with the model's tokenizer",
                        num_tokenized,
                    ),
                    ("without usage counts, measured kept", num_uncounted),
                )
                if counts
            )
        )


def record_api_steps(
    directories: dict[tuple[str, str], str], measurements: list[dict]
) -> None:
    """Write the API steps' latencies and usage counts into the lines of the results.

    Parameters
    ----------
    directories: dict[tuple[str, str], str]
        Scored results directory per dataset and target model, as find_results() finds
        them.
    measurements: list[dict]
        The calls of API_STEPS, as measure() returns them.

    Returns
    -------
    None
    """
    calls = {
        (entry["dataset"], entry["target"], entry["prompt"], entry["step"]): entry
        for entry in measurements
    }
    for (dataset, target), scored_dir in directories.items():
        if provider_of(model_identifier=target) != "huggingface":
            continue
        # Per step, the lines given its call, and those holding it without one
        num_recorded, num_missing = {}, {}
        for path in sorted(glob.glob(os.path.join(scored_dir, "*.jsonl"))):
            records = read_jsonl(path)
            changed = False
            for record in records:
                for step in API_STEPS:
                    if step not in record["latencies_ms"]:
                        continue
                    call = calls.get((dataset, target, record["prompt"], step))
                    if call is None:
                        num_missing[step] = num_missing.get(step, 0) + 1
                        continue
                    record["latencies_ms"][step] = call["latency_ms"]
                    for field in ("num_input_tokens", "num_output_tokens"):
                        record[field] = (record.get(field) or {}) | {step: call[field]}
                    num_recorded[step] = num_recorded.get(step, 0) + 1
                    changed = True
            if changed:
                write_jsonl(path=path, rows=records, mode="w")
        print(
            f"Recorded the API steps for {dataset} · {target}: "
            + ", ".join(
                f"{step} in {count} line(s)" for step, count in num_recorded.items()
            )
            + (
                "; without a call: "
                + ", ".join(
                    f"{step} in {count} line(s)" for step, count in num_missing.items()
                )
                if num_missing
                else ""
            )
        )


def main(args: argparse.Namespace) -> None:
    """Measure the steps of the drawn items, fit their latencies, and write the
    estimates; or with --record-api-steps, record the API steps of the local target
    models' lines for every item.

    Parameters
    ----------
    args: argparse.Namespace
        Run arguments.

    Returns
    -------
    None
    """
    run_name = "test" + run_suffix(
        temperature=args.temperature, num_samples=args.num_samples
    )
    directories = find_results(
        output_dir=args.output_dir, run_name=run_name, models=args.models
    )
    if args.record_api_steps:
        # Every item of the local target models, of their steps API_STEPS alone
        requests = [
            request
            for request in plan_requests(
                directories=directories,
                summary_style=args.summary_style,
                num_instances=sys.maxsize,
                num_samples=args.num_samples,
                temperature=args.temperature,
                tagging_max_tokens=args.tagging_max_tokens,
                local_backend=args.local_backend,
                seed=args.seed,
                measured_prompts={},
            )
            if request["step"] in API_STEPS
            and provider_of(model_identifier=request["target"]) == "huggingface"
            and provider_of(model_identifier=request["model_identifier"])
            != "huggingface"
        ]
        measurements = measure(
            requests=requests,
            cache_path=os.path.join(args.output_dir, "latency", "api_step_calls.jsonl"),
            api_only=True,
            local_from_results=False,
            local_backend=args.local_backend,
            num_workers=args.num_workers,
            dry_run=args.dry_run,
        )
        if not args.dry_run:
            record_api_steps(directories=directories, measurements=measurements)
        return

    cache_path = os.path.join(args.output_dir, "latency", "latency_measurements.jsonl")
    measured_prompts = {}
    for entry in read_jsonl(cache_path) if os.path.exists(cache_path) else []:
        measured_prompts.setdefault((entry["dataset"], entry["target"]), set()).add(
            entry["prompt"]
        )
    requests = plan_requests(
        directories=directories,
        summary_style=args.summary_style,
        num_instances=args.num_instances,
        num_samples=args.num_samples,
        temperature=args.temperature,
        tagging_max_tokens=args.tagging_max_tokens,
        local_backend=args.local_backend,
        seed=args.seed,
        measured_prompts=measured_prompts,
    )
    measurements = measure(
        requests=requests,
        cache_path=cache_path,
        api_only=args.api_only,
        local_from_results=args.local_from_results,
        local_backend=args.local_backend,
        num_workers=args.num_workers,
        dry_run=args.dry_run,
    )
    if args.dry_run or args.api_only:
        return

    fits = fit_latencies(measurements=measurements)
    print(
        f"\n{'Step':<24} {'Calls':>5} {'Out':>4} {'R²':>6} {'MAE (ms)':>9}  "
        "ms per input · output token, per model"
    )
    for step, fit in fits.items():
        print(
            f"{step:<24} {fit['num_calls']:>5} {fit['num_outliers']:>4} {fit['r2']:>6.3f} {fit['mae_ms']:>9.1f}  "
            + " · ".join(
                f"{model} {fit['ms_per_input_token'][model]:.3f}"
                f" / {fit['ms_per_output_token'][model]:.2f}"
                for model in fit["ms_per_input_token"]
            )
        )
    fits_path = os.path.join(args.output_dir, "latency", "latency_fits.json")
    with open(fits_path, "w") as file:
        json.dump([{"step": step, **fit} for step, fit in fits.items()], file, indent=2)
    print(f"\nSaved the fits to '{fits_path}'.")

    apply_estimates(
        directories=directories,
        fits=fits,
        measurements=measurements,
        summary_style=args.summary_style,
    )


def parse_args() -> argparse.Namespace:
    """Parse the command line.

    Returns
    -------
    argparse.Namespace
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description="Estimate the single-request latency of every step of the tagging "
        "experiments."
    )
    parser.add_argument(
        "--models",
        type=str,
        nargs="+",
        default=None,
        help="Target models, as their results directories are named. None takes every "
        "model with results.",
    )
    parser.add_argument(
        "--output-dir", type=str, default=defaults.u_tagging.U_TAGGING_RESULTS_DIR
    )
    parser.add_argument(
        "--temperature", type=float, default=defaults.shared.TEMPERATURE
    )
    parser.add_argument("--num-samples", type=int, default=defaults.shared.NUM_SAMPLES)
    parser.add_argument(
        "--summary-style",
        type=str,
        default="tagging",
        help="Summary style of the u_tagging and u_choice results.",
    )
    parser.add_argument(
        "--num-instances",
        type=int,
        default=50,
        help="Items drawn per dataset and target model, every step of which is "
        "measured.",
    )
    parser.add_argument(
        "--tagging-max-tokens",
        type=int,
        default=4096,
        help="Token cap of a tagging call, as run_tagging_experiments.py sets it.",
    )
    parser.add_argument(
        "--local-backend",
        type=str,
        default="transformers",
        choices=["transformers", "vllm"],
        help="Engine that runs the local models.",
    )
    parser.add_argument(
        "--api-only",
        action="store_true",
        default=False,
        help="Measure only the API models' steps; fits and estimates wait for a run "
        "that measures the local models' too.",
    )
    parser.add_argument(
        "--local-from-results",
        action="store_true",
        default=False,
        help="Take the local models' steps from the results instead of sending them, "
        "the amortized call predicted from the student's recorded tagging calls.",
    )
    parser.add_argument(
        "--record-api-steps",
        action="store_true",
        default=False,
        help="Send the API steps of the local target models' lines again for every "
        "item, live, and record their latency and usage counts in the results.",
    )
    parser.add_argument(
        "--num-workers", type=int, default=8, help="API requests sent at once."
    )
    parser.add_argument("--seed", type=int, default=defaults.u_tagging.SEED)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Only report the requests that would be sent; send none and change no "
        "file.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main(args=parse_args())
