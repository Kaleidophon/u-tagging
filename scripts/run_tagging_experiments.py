"""
Tag a target model's responses with <certain>/<uncertain>, deciding from its belief state.

The run has two phases. Extraction builds everything that is fixed for a target model
and a dataset, once, and caches it. For every item of the test split:

1. the target model gives --num-samples stochastic responses at --temperature;
2. the claim extraction model aggregates the stochastic ones into the unique claims
   they make;
3. the summary model writes those claims up as a belief state summary in
   --summary-style, by default "tagging": topic by topic, every claim followed by its
   support in parentheses;
4. the target model gives --num-judge-samples further stochastic responses, the
   judge samples;
5. the target model produces the tagged response of every baseline. The direct
   baseline's answer, its tags removed, is the candidate response: the one response
   per item that every other approach tags.

Every model of the tagging pipeline defaults to the target model: the tagging model,
the claim extraction and summary models of the belief state, and the model listing the
claims of the candidate response. Only the evaluation has models of its own. A local
claim extraction and summary model must be one model for both and the target or the
tagging model, since two local models do not fit on the GPU together; it reuses that
model's client. The claim extraction and summary models are never the judge, --judge-model-identifier on --judge-provider, which
extracts the claims of a response for its silver tags, so that a belief state and its
evaluation do not share a model.

The claims of step 2 and their summary are what the tagging approach and the
sample_ngram baseline work from. The judge samples are what the tagged responses of
every approach are evaluated against, and no approach sees them.

Tagging from the belief state is the approach under study, in two forms:

- u_tagging: the tagging model reads the summary and the candidate response, reasons
            about the response's claims and returns, after FINAL_ANSWER_MARKER, the
            candidate response with its claims tagged.
- u_choice: the candidate claims model, --candidate-claims-model-identifier on
            --candidate-claims-provider, by default the target model, local or not,
            first lists the claims of the candidate response, each with the quote of
            the response it is made in, located in the response by
            extract_candidate_claims() and cached per candidate and model in
            <split run>/candidate_claims.jsonl. When it is not the claim extraction
            model, the files of u_choice and the amortized model carry
            "_claims_<model>" in their name, beside those whose claims the claim
            extraction model listed. The tagging model reads the summary,
            the candidate response and its located claims and replies with nothing
            but "certain" or "uncertain" for each. It does so without reasoning: the
            prompt asks for none, and an API model is called as one that reasons as
            little as it can (get_client() with reasoning=False), while every other
            call of the run, the candidate claims before it included, keeps its
            model's reasoning. The quote of every claim is then tagged with its
            choice, so the text of the candidate response never changes.

With --tagging-context, u_tagging and u_choice decide from something else than the
summary: the unique claims of the samples, each with its support ("claims"), or the
samples themselves ("samples"), under prompts edited to say so
(TAGGING_CONTEXT_EDITS in src/prompts/tagging.py). Either is cut, whole claims or
samples from the end, to fit the tagging model's context window
(build_tagging_contexts()), and their files are named <tagger>_context_<context>
rather than <tagger>_<style>. The amortized model's teacher keeps the summary.

The u_tagging prompt of a tagging model in defaults.shared.TAGGING_MODELS_WITHOUT_WRITTEN_REASONING
(Claude) does not ask it to reason before the tagged response, as Anthropic's safety
classifier refuses that prompt; it replies with "Final answer:" and the tagged response.

Its cost is amortized by a third approach:

- amortized: a small local model, --amortized-model-identifier, is shown the
            question and the candidate response alone, without a belief state, and
            replies with nothing but the tagged response, decoded under the same
            constraint as every local tagging model. It is trained with LoRA SFT on
            the tagged responses u_choice, with the run's tagging model, gives on the
            train splits of --train-datasets, SimpleQA alone by default, built by the
            same pipeline per dataset and merged. The Hugging Face Trainer logs the
            train loss and the loss on the validation split of every train dataset,
            each on its own, to Weights & Biases. The adapter is
            merged into the weights and the model written to disk, from where it is
            loaded for testing, so that one model is tested on every dataset of
            --test-datasets, out of distribution on those it was not trained on. It
            is deleted as the run ends unless --save-amortized-model keeps it; a
            model kept by an earlier run is loaded instead of trained
            (--overwrite-amortized-model trains it afresh).
            It runs only when --methods names it.

The baselines use the target model alone, without a belief state:

- direct:   the target model answers and tags in one step. It may reason first and
            gives its answer after FINAL_ANSWER_MARKER; the reasoning before the
            marker is kept apart from the tagged response.
- self_reflection: the target model is shown the candidate response, its own
            answer, and tags it. It may reason first and gives the tagged answer
            after FINAL_ANSWER_MARKER. A local target model on the transformers
            backend does so under the same constrained decoding as the tagging
            model; on the vLLM backend only the tagging model is constrained.
- sample_ngram: no model tags. The content-word n-grams of the candidate response
            are certain when at least half of the stochastic samples contain them,
            uncertain when fewer but at least one do, and untagged when none does;
            see tag_from_sample_ngrams().

The target and the tagging model are each local ("huggingface") or API-based, and can be
the same model. A local tagging model decodes under a constraint, so it can only insert
tags into the candidate response, never reword it: ConstrainedAnnotationLogitsProcessor
on the transformers backend, the grammar of build_grammar() on the vLLM backend. So
does the amortized model, on either backend.

What extraction builds and what the tagging model returns is cached and reloaded, for
as long as the prompts and models that built it are the ones of the run: a cached
record carries a fingerprint of them, and one made under other prompts or models is
built anew. Every cache is appended to after each batch of --batch-size items, so a
run that a failing API call ends keeps what it finished and the next run takes up from
there. An approach is evaluated once all of its responses are tagged.

--ignore-cache generates everything afresh and appends it to the caches, where it
supersedes what they held. --replace-cache does the same and first empties the files
the run writes to: the target model's records in the two samples caches, and the
belief state, baseline, tagged response and results files of the run, so that they
hold nothing but what this run produced.

Every batch of samples, of belief states and of tagged responses is looked over by
detect_canaries() as it is built, which prints a warning with examples when the batch
shows signs of a pipeline that is not working: generations cut off or empty, calls
too fast or too slow, belief states without claims or whose claims were not parsed
sensibly, samples repeating each other or all the same, responses without tags, or
long responses tagged nearly whole. The silver tags are
looked over the same way, as they are made. A warning does not end the run.

    <output_dir>/items/<dataset>/<target>/<split run>/samples.jsonl    stochastic samples
    <output_dir>/items/<dataset>/<target>/<split run>/judge_samples[_<m>].jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/belief_states[_<style>].jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/baselines/<baseline>.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/tagged/<tagger>_<style>.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/tagged/<tagger>_<style>_choice.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/candidate_claims.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/tagged/<student>_amortized_<tagger>_<train datasets>_<style>.jsonl
    <output_dir>/tagging_models/<student>_amortized_<tagger>_<train datasets>/<target>/<run>_<style>/

With --hub-namespace, a trained amortized model is pushed to a private repository of
that Hugging Face user or organisation as soon as training ends, the repository deleted
and made anew so that nothing of an earlier model stays, and is tested from there. It is
written to disk only when the push failed, or when --save-amortized-model keeps it, so
that a run killed before its end leaves no copy behind. With --hub-collection it is
added to that collection. A later run without a local copy loads the model from the repository. The repository is named after the model's label,
<student>_amortized_<tagger>_<train datasets>, with a digest of its directory below
tagging_models/ appended. The Hugging Face token is read as
HF_TOKEN from secret.py, or else from the environment or `hf auth login`.

where <split run> is the split, followed by "_temperature_<t>_num_samples_<n>" only
when <t> or <n> differs from defaults.shared.TEMPERATURE and defaults.shared.NUM_SAMPLES
(src.tagging.results.run_suffix()); the judge samples' file carries "_<m>" only when
<m> differs from defaults.u_tagging.NUM_JUDGE_SAMPLES, and the belief states' file
"_<style>" only when the summary style differs from defaults.u_tagging.SUMMARY_STYLE.
A run with another
--num-samples at the same split and temperature reuses what its siblings, the split
runs that differ in <n> alone, already hold: their samples, topped up with fresh ones
where they have fewer than asked for, their judge samples likewise, and their direct
and self_reflection responses, which do not depend on the samples. All are copied into
the run's own caches. The item-level results
of every approach (--methods) go to a file of their own, one line per item:

    <output_dir>/items/<dataset>/<target>/<split run>/scored/direct.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/scored/self_reflection.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/scored/sample_ngram.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/scored/<tagger>_<style>.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/scored/<tagger>_<style>_choice.jsonl
    <output_dir>/items/<dataset>/<target>/<split run>/scored/<student>_amortized_<tagger>_<train datasets>_<style>.jsonl

A baseline's file carries its name. The file of the tagging approach carries the tagging
model's name, which is the target model's when that model tags its own responses, and
the summary style, so that runs over several styles stay apart. Each line holds the
tagged response, the reasoning the model gave before it under "reasoning", its raw
evaluation measurements and its latencies. A later run replaces
the lines of the items it covers and reuses the measurements of a response that came
out the same, as long as its judge samples and the way it is measured are the same
too.

A run ends by printing one table over all results files of its run directory, those
of approaches an earlier run evaluated included: per approach, over the items of this
run, the word-level F1 of the tags against the silver tags, which credits every word
given the silver tag whatever the ends of its span, and the graded
appropriateness, the metrics of SHOWN_METRICS, which are also all a run prints per
approach it evaluates. TypeSafe's decision API (Jev) measures both
against the judge samples. The silver tags of a response come from
produce_silver_tags(): the judge extracts its claims with Claimify,
and a claim is certain when at least defaults.u_tagging.CERTAIN_SUPPORT_THRESHOLD of the judge
samples support it; they are cached per candidate response in
<split run>/silver_tags.jsonl. The
graded appropriateness is the AUROC of the support of the tagged spans, the share of
the judge samples supporting what the response states with each span, telling spans
tagged certain from spans tagged uncertain. The Jev key is read as TYPESAFE_API_KEY
from secret.py.

Every model call is timed in milliseconds, and its latency is cached with what the
call produced, as is whether the reply was cut off at its token cap ("truncated", per
sample, claim extraction, summary and tagged response). Each result line
gathers the latencies of the steps its approach ran under "latencies_ms", per step
under "latencies_batch_api" whether its latency is a share of a Batch API job's time
rather than that of a single request (estimate_tagging_latencies.py estimates every
step's single-request latency, under "latencies_ms_est"), and per step under
"num_input_tokens" and "num_output_tokens" the tokens of its prompt and reply, hidden
reasoning included, as the provider's usage or the local tokenizer counted them:

    candidate_response   the direct baseline's call, whose answer the candidate
                         response is
    samples              the target model writing each stochastic sample, as a list
    claim_extraction     the claim extraction model reading the samples
    summary              the summary model writing the belief state summary
    candidate_claims     the candidate claims model listing the candidate
                         response's claims with their quotes, named in u_choice's
                         result lines as "candidate_claims_model_identifier"
    tagging              the model writing the tagged response

u_tagging runs all steps but candidate_claims, u_choice all six, self_reflection and
amortized the first and the last, and direct only the last, where the target model answers and tags at once.
sample_ngram runs the first two, and its tagging latency is the time its computation takes. A step an approach
does not run, or that was not timed, is left out.

Every dataset of --test-datasets (by default SimpleQA, AmbigQA, LongFact and ELI5) is
run on its own: its --test-split, its caches and its table. The amortized model is
trained on the --train-split of every dataset of --train-datasets, merged, and
validated on the validation split of each, apart (--validation-split, or the one
split_records() makes); their test splits stay apart too. A dataset offering only one split (or the same data under both
names) is divided into train / validation / test with split_records() instead.
--num-items, --num-train-items and --num-validation-items cap the items per dataset.

Example usage:
    python -m scripts.run_tagging_experiments \\
        --train-datasets simpleqa --test-datasets simpleqa ambig_qa longfact eli5 \\
        --target-provider openai --target-model-identifier gpt-5.4-mini \\
        --tagging-provider openai --tagging-model-identifier gpt-5.4-mini \\
        --methods u_choice amortized --amortized-model-identifier Qwen/Qwen3-4B
"""

# STD
import argparse
import atexit
from collections.abc import Callable
from itertools import batched, groupby
import glob
import hashlib
import json
import math
import multiprocessing
import os
import random
import re
import shutil
import string
import time
import warnings

# EXT
from datasets import Dataset
from huggingface_hub import HfApi
import numpy as np
from peft import LoraConfig, get_peft_model
from sklearn.utils.class_weight import compute_class_weight
import torch
from tqdm import tqdm
from transformers import (
    AutoConfig,
    AutoModelForCausalLM,
    AutoTokenizer,
    DataCollatorForSeq2Seq,
    Trainer,
    TrainerCallback,
    TrainingArguments,
)
import wandb

# PROJECT
from src.belief_state.aggregation import (
    aggregate,
    extract_candidate_claims,
    summarize_belief_states,
)
from src.belief_state.base import BeliefState
from src.belief_state.answers import belief_state_record
from src.canaries import (
    check_aggregation,
    check_belief_states,
    check_generations,
    check_identical_samples,
    collect_generations,
    report_canaries,
    report_sample_block,
)
from src.client import JevClient, LazyClient, LLMClient, get_client
from src.emissions import track_emissions
from src.data import load as load_dataset
from src.data.registry import REGISTRY
import src.defaults as defaults
from src.tagging.tags import (
    TAG_PATTERN,
    TAGS,
    insert_claim_tags,
)
from src.tagging.silver import (
    produce_silver_tags,
)
from src.tagging.evaluation import (
    get_candidate_response,
    is_candidate_rewritten,
    measure_tag_usage,
    summarize_tag_appropriateness,
    summarize_tag_faithfulness,
    summarize_tag_usage,
)
from src.sampling import build_sampling_client, get_samples
from src.api_keys import import_secrets
from src.prompts import (
    AGGREGATION_PROMPT,
    AMORTIZED_TAGGING_SYSTEM_PROMPT,
    AMORTIZED_TAGGING_USER_PROMPT,
    CANDIDATE_CLAIM_EXTRACTION_PROMPT,
    CHOICE_TAGGING_SYSTEM_PROMPTS,
    CHOICE_TAGGING_USER_PROMPTS,
    CLAIMIFY_BATCH_INSTRUCTIONS,
    CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT,
    CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT,
    CLAIMIFY_QUOTE_INSTRUCTIONS,
    CLAIMIFY_SELECTION_SYSTEM_PROMPT,
    CLAIMIFY_USER_PROMPT,
    TAGGING_CONTEXT_LABELS,
    U_TAGGING_SYSTEM_PROMPTS,
    U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING,
    U_TAGGING_USER_PROMPTS,
    DIRECT_TAGGING_SYSTEM_PROMPT,
    DIRECT_TAGGING_USER_PROMPT,
    FINAL_ANSWER_MARKER,
    JEV_CLAIM_SUPPORT_CRITERIA,
    JEV_CLAIM_SUPPORT_INSTRUCTIONS,
    PROMPT_TEMPLATES,
    SELF_REFLECTION_TAGGING_SYSTEM_PROMPT,
    SELF_REFLECTION_TAGGING_USER_PROMPT,
)
from src.tagging.results import approach_file_stem, run_suffix, sibling_run_dirs
from src.jsonl import fingerprint, read_cache, read_jsonl, write_jsonl

# Echoes of the tagging prompts that a reply can carry around its answer: the "Answer:"
# the user prompts end with, at the start of the answer or on a line of its own at its
# end, and the <answer> tags the self-reflection prompt shows the answer to tag in
PROMPT_ECHO_PATTERN = re.compile(
    r"\A\s*\**answer:\**|^\s*\**answer:?\**\s*\Z|</?answer>",
    flags=re.IGNORECASE | re.MULTILINE,
)

# A line of u_choice's reply holding the choice for one claim: the claim's number at
# its start and the tag as its last word, as "1 | certain" has them, and as do the
# forms the model also writes: with the punctuation of the numbered list ("1. |
# certain"), with the claim repeated before the bar ("1. Bach was born in 1685. |
# certain"), and without the bar ("1. certain"), with any bullets or emphasis around,
# and with letters run on to the tag, as Claude Haiku 5.5 now and then writes
# "certainon"
CHOICE_LINE_PATTERN = re.compile(
    r"^\W*(\d+)(?:[^\n]*?\W)?(certain|uncertain)[a-z]*\W*$",
    flags=re.IGNORECASE | re.MULTILINE,
)

# Metrics a run prints, by the name of their column and their key in the metrics
# evaluate() returns
SHOWN_METRICS = {
    "Word F1": "word_f1_tags",
    "Approp. (graded)": "appropriateness_graded_tags",
}
# Per approach, the steps before tagging that it runs and so reports the latency of.
# "u_tagging" and "u_choice" are the tagging approaches, "amortized" the small model
# trained on u_choice's tags; the others are the baselines.
UPSTREAM_STEPS = {
    "u_tagging": ("candidate_response", "samples", "claim_extraction", "summary"),
    "u_choice": (
        "candidate_response",
        "samples",
        "claim_extraction",
        "summary",
        "candidate_claims",
    ),
    "amortized": ("candidate_response",),
    "direct": (),
    "self_reflection": ("candidate_response",),
    "sample_ngram": ("candidate_response", "samples"),
}


def split_records(
    records: list,
    seed: int,
    train_frac: float = 0.4,
    val_frac: float = 0.2,
) -> tuple[list, list, list]:
    """Split records.

    Parameters
    ----------
    records: list
        Records to split.
    seed: int
        Seed for the shuffle, so a split is reproducible.
    train_frac: float
        Fraction going to train.
    val_frac: float
        Fraction going to validation; the remainder is test.

    Returns
    -------
    tuple[list, list, list]
        The train, validation and test splits.
    """
    rng = random.Random(seed)
    records = list(records)
    rng.shuffle(records)
    n = len(records)
    num_train = int(train_frac * n)
    num_val = int(val_frac * n)
    return (
        records[:num_train],
        records[num_train : num_train + num_val],
        records[num_train + num_val :],
    )


def load_splits(args: argparse.Namespace) -> dict[str, list]:
    """Load the train, validation and test items, splitting a dataset of one split.

    A dataset counts as having one split when the train or test split fails to load,
    or when both load the same queries (an adapter serving one file under every split
    name). Its items are then divided into train / validation / test by
    split_records(). A dataset of several splits takes its validation items from
    --validation-split, and has none when that split fails to load or shares queries
    with the train or test split.

    With a cap on the items of a split, they are drawn at random, and a larger cap
    draws the items of a smaller one first, in the same order.

    Parameters
    ----------
    args: argparse.Namespace
        Run arguments, supplying the dataset, the split names, the item caps and seed.

    Returns
    -------
    dict[str, list]
        DatasetItems under "train", "validation" and "test".
    """
    try:
        splits = {
            "train": load_dataset(
                identifier=args.dataset_identifier, split=args.train_split
            ),
            "test": load_dataset(
                identifier=args.dataset_identifier, split=args.test_split
            ),
        }
        single_split = {item.query for item in splits["train"]} == {
            item.query for item in splits["test"]
        }
    except (ValueError, KeyError):
        single_split = True

    if not single_split:
        try:
            splits["validation"] = load_dataset(
                identifier=args.dataset_identifier, split=args.validation_split
            )
        except (ValueError, KeyError):
            splits["validation"] = []
        if {item.query for item in splits["validation"]} & {
            item.query for item in splits["train"] + splits["test"]
        }:
            splits["validation"] = []
        if not splits["validation"]:
            print(
                f"'{args.dataset_identifier}' has no validation split "
                f"'{args.validation_split}' of its own: it has no validation items."
            )

    if single_split:
        # Loaded under the adapter's own default split, the one it knows it has
        items = REGISTRY[args.dataset_identifier]().load()
        train_items, val_items, test_items = split_records(
            records=items, seed=args.seed
        )
        print(
            f"'{args.dataset_identifier}' has a single split: divided its {len(items)} "
            f"item(s) into train={len(train_items)}, validation={len(val_items)}, "
            f"test={len(test_items)}."
        )
        splits = {"train": train_items, "validation": val_items, "test": test_items}

    # A partial shuffle, as random.sample() makes of a small population, with a
    # generator of its own per split: the items are the first num_items of one order
    # fixed by the seed, so that a run over more items holds those of a run over
    # fewer, and their samples, belief states and results are reused from the cache
    for split, num_items in (
        ("train", args.num_train_items),
        ("validation", args.num_validation_items),
        ("test", args.num_items),
    ):
        if num_items is not None and num_items < len(splits[split]):
            rng = random.Random(args.seed)
            pool = list(splits[split])
            drawn = []
            for index in range(num_items):
                position = rng.randrange(len(pool) - index)
                drawn.append(pool[position])
                pool[position] = pool[len(pool) - index - 1]
            splits[split] = drawn

    return splits


def get_belief_states(
    items: list,
    target_client: LLMClient,
    belief_state_client: LLMClient,
    run_dir: str,
    args: argparse.Namespace,
    with_baselines: bool,
) -> list[dict]:
    """Sample the target model on ``items`` and turn its samples into belief states.

    Samples go through get_samples() and its cache; belief states are cached by query,
    the two models that made them, the prompts those were given and the number of
    judge samples, and only the missing ones are aggregated and summarized. A belief
    state whose claims were extracted the same way, and whose summary alone is stale,
    keeps its claims and samples and is only summarized again. The direct baseline is
    always produced, as the candidate response is its answer without tags. With
    ``with_baselines``, the items are being built for evaluation: the judge samples
    are drawn, in a samples cache of their own, and the tagged responses of the other
    baselines are produced:
    by the target model, cached per baseline by tag_responses(), or from the samples
    by tag_from_sample_ngrams().

    Parameters
    ----------
    items: list[DatasetItem]
        Items to build belief states for.
    target_client: LLMClient
        Client serving the target model.
    belief_state_client: LLMClient
        Client serving the claim extraction and summary models.
    run_dir: str
        Directory of the run of the split, which holds its samples, judge samples and
        belief states, so that each split and sampling setup has its own.
    args: argparse.Namespace
        Run arguments.
    with_baselines: bool
        Whether to produce the judge samples and the tagged responses of the
        baselines other than direct as well.

    Returns
    -------
    list[dict]
        One belief state record per item, in the order given, as belief_state_record()
        writes them: "query", "candidate_response", "summary", "claims", "samples",
        "judge_samples", "gold", with the direct baseline's answer as
        "candidate_response". The judge samples are empty without
        ``with_baselines``. Under "baselines", by the baseline's name, each holds the
        "tagged_response" of the direct baseline, and with ``with_baselines`` of
        every baseline, with the "latency_ms" of producing it, and for the baselines
        a model produced the "reasoning" it gave beforehand and whether its reply was
        "truncated" at the token cap.
    """
    sampling = dict(
        items=items,
        provider=args.target_provider,
        model_identifier=args.target_model_identifier,
        secrets={},
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        batch_size=args.batch_size,
        reuse_cache=not args.ignore_cache,
        replace_cache=args.replace_cache,
        client=target_client,
        # The candidate response is the direct baseline's answer, not a sample
        with_candidate=False,
        # Sampling is the expensive part, so its batches are looked over as they come
        on_block=report_sample_block,
    )
    # The runs whose split differs from this one's in the number of samples alone,
    # whose samples are reused
    sibling_runs = [
        sibling
        for sibling in sibling_run_dirs(
            model_dir=os.path.dirname(run_dir),
            split=os.path.basename(run_dir).split("_")[0],
            temperature=args.temperature,
        )
        if sibling != run_dir
    ]
    samples_per_item = get_samples(
        cache_dir=run_dir,
        num_samples=args.num_samples,
        fallback_paths=[
            os.path.join(sibling, "samples.jsonl")
            for sibling in sibling_runs
            if os.path.exists(os.path.join(sibling, "samples.jsonl"))
        ],
        **sampling,
    )
    # The judge samples have a cache of their own, by their number. A candidate
    # response a set cached before holds is not among them
    judge_samples_per_item = (
        [
            [sample for sample in samples if not sample.is_candidate]
            for samples in get_samples(
                cache_dir=run_dir,
                cache_name=(
                    "judge_samples.jsonl"
                    if args.num_judge_samples == defaults.u_tagging.NUM_JUDGE_SAMPLES
                    else f"judge_samples_{args.num_judge_samples}.jsonl"
                ),
                num_samples=args.num_judge_samples,
                fallback_paths=[
                    path
                    for sibling in [run_dir, *sibling_runs]
                    for path in glob.glob(os.path.join(sibling, "judge_samples*.jsonl"))
                ],
                **sampling,
            )
        ]
        if with_baselines
        else [[] for _ in items]
    )
    cache_path = os.path.join(
        run_dir,
        "belief_states.jsonl"
        if args.summary_style == defaults.u_tagging.SUMMARY_STYLE
        else f"belief_states_{args.summary_style}.jsonl",
    )
    if args.replace_cache and os.path.exists(cache_path):
        os.remove(cache_path)

    # What the claims of a belief state are extracted with, and what its summary is
    # written with on top: a record built with other prompts, token caps or number of
    # judge samples, or on samples drawn under another system prompt of the target
    # model, or under another system prompt of the extraction or summary model, is
    # stale. A record stale in its summary alone keeps its claims, and is only
    # summarized again. A model without a system prompt adds nothing
    target_system_prompt = defaults.shared.TARGET_SYSTEM_PROMPTS.get(
        args.target_model_identifier
    )
    extraction_system_prompt = defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS.get(
        args.extraction_model_identifier
    )
    summary_system_prompt = defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS.get(
        args.summary_model_identifier
    )
    claims_fingerprint = fingerprint(
        AGGREGATION_PROMPT,
        str(defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS),
        str(args.num_judge_samples if with_baselines else 0),
        *([target_system_prompt] if target_system_prompt is not None else []),
        *([extraction_system_prompt] if extraction_system_prompt is not None else []),
    )
    prompt_fingerprint = fingerprint(
        claims_fingerprint,
        PROMPT_TEMPLATES.get(args.summary_style) or "",
        str(defaults.u_tagging.SUMMARY_MAX_TOKENS),
        str(defaults.shared.SUMMARY_MAX_LEFT_OUT_SUPPORT),
        *([summary_system_prompt] if summary_system_prompt is not None else []),
    )

    def _create_cache_key(query):
        return (
            query,
            args.extraction_model_identifier,
            args.summary_model_identifier,
            prompt_fingerprint,
        )

    cached = (
        read_cache(
            path=cache_path,
            key=lambda record: (
                record["query"],
                record.get("extraction_model_identifier"),
                record.get("summary_model_identifier"),
                record.get("prompt_fingerprint"),
            ),
            value=lambda record: record,
        )
        if not args.ignore_cache
        else {}
    )
    pending = [
        index
        for index, item in enumerate(items)
        if _create_cache_key(query=item.query) not in cached
    ]
    # Per query, the latest record of the extraction model, whose claims and judge
    # samples a pending item reuses when they were made the same way. A record
    # without a claims fingerprint is reused when it holds as many judge samples
    latest = (
        read_cache(
            path=cache_path,
            key=lambda record: (
                record["query"],
                record.get("extraction_model_identifier"),
            ),
            value=lambda record: record,
        )
        if not args.ignore_cache
        else {}
    )
    reusable = {}
    for index in pending:
        record = latest.get((items[index].query, args.extraction_model_identifier))
        if record is not None and (
            record.get("claims_fingerprint") == claims_fingerprint
            or (
                "claims_fingerprint" not in record
                and len(record.get("judge_samples", []))
                == (args.num_judge_samples if with_baselines else 0)
            )
        ):
            reusable[index] = record
    print(
        f"Reusing {len(items) - len(pending)} cached belief state(s) from "
        f"'{cache_path}'; summarizing {len(reusable)} again, on their cached claims; "
        f"building {len(pending) - len(reusable)}."
    )

    # One aggregation call per item built, and one summary call per item unless the
    # summary is the samples themselves
    num_summary_calls = 0 if args.summary_style == "samples" else 1
    with tqdm(
        total=len(pending) * num_summary_calls + len(pending) - len(reusable),
        desc="Building belief states",
        unit="call",
    ) as progress:
        # A client using a Batch API builds belief states in larger blocks
        for block in batched(
            pending,
            defaults.shared.BATCH_API_BATCH_SIZE
            if belief_state_client.use_batch_api
            else args.batch_size,
        ):
            built = [index for index in block if index not in reusable]
            belief_states = dict(
                zip(
                    built,
                    aggregate(
                        queries=[items[index].query for index in built],
                        samples_per_item=[samples_per_item[index] for index in built],
                        model_identifier=args.extraction_model_identifier,
                        client=belief_state_client,
                        batch_size=args.batch_size,
                        progress=progress,
                    )
                    if built
                    else [],
                )
            )
            for index in built:
                belief_states[index].judge_samples = judge_samples_per_item[index]
            belief_states.update(
                (index, BeliefState.from_record(record=reusable[index]))
                for index in block
                if index in reusable
            )
            belief_states = [belief_states[index] for index in block]
            summarize_belief_states(
                belief_states=belief_states,
                style=args.summary_style,
                client=belief_state_client,
                model_identifier=args.summary_model_identifier,
                max_tokens=defaults.u_tagging.SUMMARY_MAX_TOKENS,
                batch_size=args.batch_size,
                progress=progress,
            )
            records = [
                belief_state_record(
                    belief_state=belief_state,
                    summary_style=args.summary_style,
                    item=items[index],
                    target_model_identifier=args.target_model_identifier,
                    extraction_model_identifier=args.extraction_model_identifier,
                    summary_model_identifier=args.summary_model_identifier,
                    prompt_fingerprint=prompt_fingerprint,
                    claims_fingerprint=claims_fingerprint,
                )
                for index, belief_state in zip(block, belief_states)
            ]
            # Appended batch by batch, so an interrupted run keeps what it built
            write_jsonl(path=cache_path, rows=records, mode="a")
            # The samples were looked over when they were drawn
            report_canaries(
                findings=check_belief_states(records=records, samples_checked=True)
            )
            cached.update(
                (_create_cache_key(query=record["query"]), record) for record in records
            )

    records = [dict(cached[_create_cache_key(query=item.query)]) for item in items]
    queries = [record["query"] for record in records]

    # The direct baseline answers and tags in one step, giving its answer after
    # FINAL_ANSWER_MARKER, under the target model's addition to the prompt in
    # defaults.u_tagging.DIRECT_TAGGING_PROMPT_ADDITIONS if it has one. That answer without its
    # tags, closed or not, is the candidate response every other approach tags
    # The run directories of the sibling runs
    print("\nBaseline: direct")
    direct_rows = tag_responses(
        queries=queries,
        user_prompts=[
            DIRECT_TAGGING_USER_PROMPT.format(query=query) for query in queries
        ],
        system_prompt=DIRECT_TAGGING_SYSTEM_PROMPT
        + defaults.u_tagging.DIRECT_TAGGING_PROMPT_ADDITIONS.get(
            args.target_model_identifier, ""
        ),
        client=target_client,
        model_identifier=args.target_model_identifier,
        constrain_to=None,
        answer_marker=FINAL_ANSWER_MARKER,
        cache_path=os.path.join(run_dir, "baselines", "direct.jsonl"),
        args=args,
        fallback_cache_paths=[
            path
            for sibling in sibling_runs
            for path in glob.glob(os.path.join(sibling, "baselines", "direct.jsonl"))
        ],
    )
    for record, row in zip(records, direct_rows):
        record["candidate_response"] = TAG_PATTERN.sub(
            "", row["tagged_response"]
        ).strip()
        record["baselines"] = {"direct": row}
    if not with_baselines:
        return records

    # The target model tags the candidate response, which a local model on the
    # transformers backend is constrained to. The vLLM backend constrains the
    # tagging model only, so a target model on it tags freely
    print("\nBaseline: self_reflection")
    candidate_responses = [record["candidate_response"] for record in records]
    self_reflection_rows = tag_responses(
        queries=queries,
        user_prompts=[
            SELF_REFLECTION_TAGGING_USER_PROMPT.format(query=query, answer=answer)
            for query, answer in zip(queries, candidate_responses)
        ],
        system_prompt=SELF_REFLECTION_TAGGING_SYSTEM_PROMPT,
        client=target_client,
        model_identifier=args.target_model_identifier,
        constrain_to=(
            candidate_responses
            if args.target_provider == "huggingface"
            and args.local_backend == "transformers"
            else None
        ),
        answer_marker=FINAL_ANSWER_MARKER,
        cache_path=os.path.join(run_dir, "baselines", "self_reflection.jsonl"),
        args=args,
        fallback_cache_paths=[
            path
            for sibling in sibling_runs
            for path in glob.glob(
                os.path.join(sibling, "baselines", "self_reflection.jsonl")
            )
        ],
    )
    for record, row in zip(records, self_reflection_rows):
        record["baselines"]["self_reflection"] = row

    # The n-gram baseline calls no model: its latency is the time the tagging takes
    for record in records:
        start = time.perf_counter()
        tagged_response = tag_from_sample_ngrams(
            query=record["query"],
            candidate_response=record["candidate_response"],
            samples=[
                sample["text"]
                for sample in record["samples"]
                if not sample["is_candidate"]
            ],
            ngram_sizes=args.ngram_sizes,
        )
        record["baselines"]["sample_ngram"] = {
            "tagged_response": tagged_response,
            "latency_ms": (time.perf_counter() - start) * 1000,
        }
    # Its latency is not that of a call, so it is left out of the latency canaries
    detect_canaries(
        records=[
            {
                "query": record["query"],
                "tagged_response": record["baselines"]["sample_ngram"][
                    "tagged_response"
                ],
            }
            for record in records
        ]
    )

    return records


def detect_canaries(records: list[dict]) -> list[str]:
    """Warn about signs that a batch of the pipeline's output is not as it should be.

    A batch holds the samples of some items, their belief states, or tagged
    responses of a baseline or of the tagging approach. The samples and belief states
    go through src.canaries.check_belief_states(): generations cut off or empty,
    calls too fast or too slow, aggregation replies not parsed sensibly, and samples
    repeating each other. A tagged response is a generation too, checked the same
    way, and the tagged responses are further warned about when:

    - none of them holds a tag, or, among at least
      defaults.u_tagging.CANARY_MIN_RESPONSES_FOR_TAG_BALANCE of them, none holds one of the
      two tags;
    - among at least defaults.u_tagging.CANARY_MIN_RESPONSES_FOR_TAG_BALANCE tagged responses
      of defaults.u_tagging.CANARY_MIN_WORDS_FOR_COVERAGE words or more, more than
      defaults.u_tagging.CANARY_MAX_FULLY_TAGGED_FRACTION have tags covering more than
      defaults.u_tagging.CANARY_MAX_TAG_COVERAGE of their characters, so that their tags tell
      their claims apart no better than one tag around the whole response would.

    Each warning is printed with up to defaults.shared.CANARY_NUM_EXAMPLES examples. Nothing
    is raised and no record is changed.

    Parameters
    ----------
    records: list[dict]
        One batch: records with a "query" and its "samples", belief state records as
        belief_state_record() writes them, or rows as tag_responses() builds them.

    Returns
    -------
    list[str]
        The warnings printed, one per problem found; empty when there is none.
    """
    tagged = [record for record in records if "tagged_response" in record]

    # The tagged responses are checked with the samples and belief states'
    # generations, so that a batch mixing them is warned about once
    findings = check_generations(
        generations=collect_generations(records=records)
        + [
            {
                "kind": "tagged response",
                "query": row["query"],
                "text": row["tagged_response"],
                "latency_ms": row.get("latency_ms"),
                "truncated": row.get("truncated"),
            }
            for row in tagged
        ]
    )
    findings += check_aggregation(records=records)
    findings += check_identical_samples(records=records)

    with_tag = {
        tag: [row for row in tagged if f"<{tag}>" in row["tagged_response"]]
        for tag in TAGS
    }
    if tagged and not any(with_tag.values()):
        findings.append(
            (
                f"none of {len(tagged)} tagged response(s) holds a tag",
                [repr(row["tagged_response"][:60]) for row in tagged],
            )
        )
    elif len(tagged) >= defaults.u_tagging.CANARY_MIN_RESPONSES_FOR_TAG_BALANCE:
        findings.extend(
            (
                f"none of {len(tagged)} tagged response(s) holds a <{tag}> tag",
                [repr(row["tagged_response"][:60]) for row in tagged],
            )
            for tag, rows in with_tag.items()
            if not rows
        )

    # Tag coverage, read the way the evaluation reads the tags, of the responses longer
    # than a short answer stating one fact
    long_rows = [
        row
        for row in tagged
        if len(TAG_PATTERN.sub("", row["tagged_response"]).split())
        >= defaults.u_tagging.CANARY_MIN_WORDS_FOR_COVERAGE
    ]
    usages = measure_tag_usage(
        records=[{"response": row["tagged_response"]} for row in long_rows]
    )
    covered = [
        (row, usage["num_tagged_chars"] / usage["num_chars"])
        for row, usage in zip(long_rows, usages)
        if usage["num_tagged_chars"]
        > defaults.u_tagging.CANARY_MAX_TAG_COVERAGE * usage["num_chars"]
    ]
    if len(
        long_rows
    ) >= defaults.u_tagging.CANARY_MIN_RESPONSES_FOR_TAG_BALANCE and len(
        covered
    ) > defaults.u_tagging.CANARY_MAX_FULLY_TAGGED_FRACTION * len(long_rows):
        findings.append(
            (
                f"{len(covered)} of {len(long_rows)} tagged response(s) of "
                f"{defaults.u_tagging.CANARY_MIN_WORDS_FOR_COVERAGE} words or more have more "
                f"than {defaults.u_tagging.CANARY_MAX_TAG_COVERAGE:.0%} of their characters "
                "tagged",
                [
                    f"{coverage:.0%} tagged for {row['query'][:60]!r}"
                    for row, coverage in covered
                ],
            )
        )

    return report_canaries(findings=findings)


def tag_from_sample_ngrams(
    query: str, candidate_response: str, samples: list[str], ngram_sizes: list[int]
) -> str:
    """Tag a candidate response by how often its word n-grams occur in the samples.

    Only content words count: words that are neither stopwords nor words of the
    query, compared without case or surrounding punctuation. The n-grams of the
    candidate response are runs of its content words, the words left out in between
    notwithstanding, and an n-gram occurs in a sample when the sample's content words
    hold the same run. Its frequency is the number of samples it occurs in.

    An n-gram no sample holds is left alone. The others are taken in order of
    frequency, the more frequent first and of two equally frequent ones the longer.
    Each is certain when it occurs in at least half of the samples and uncertain when
    it occurs in fewer, and gives that tag to all the words from its first to its
    last, unless one of them already has the other tag. Neighbouring words with the
    same tag then form one span.

    Parameters
    ----------
    query: str
        Query the response answers, whose words are not content words.
    candidate_response: str
        Response to tag.
    samples: list[str]
        Stochastic samples of the target model for the query. Without any, nothing is
        tagged.
    ngram_sizes: list[int]
        Numbers of content words an n-gram may have.

    Returns
    -------
    str
        The candidate response with <certain>/<uncertain> tags inserted and its text
        unchanged.
    """

    def _comparable(word: str) -> str:
        return word.lower().strip(string.punctuation)

    excluded = (
        defaults.u_tagging.STOPWORDS
        | {_comparable(word) for word in query.split()}
        | {""}
    )
    if not samples:
        return candidate_response

    sample_ngrams = []
    for sample in samples:
        words = [
            word for word in map(_comparable, sample.split()) if word not in excluded
        ]
        sample_ngrams.append(
            {
                tuple(words[start : start + size])
                for size in ngram_sizes
                for start in range(len(words) - size + 1)
            }
        )

    # Every word of the response with its place in the text, and the content words
    # among them by their position in that list
    matches = list(re.finditer(r"\S+", candidate_response))
    content_words = [
        (position, _comparable(match.group()))
        for position, match in enumerate(matches)
        if _comparable(match.group()) not in excluded
    ]

    # Per n-gram of the response: its frequency, its size, and its first and last word
    ngrams = []
    for size in ngram_sizes:
        for start in range(len(content_words) - size + 1):
            ngram = tuple(word for _, word in content_words[start : start + size])
            ngrams.append(
                (
                    sum(ngram in in_sample for in_sample in sample_ngrams),
                    size,
                    content_words[start][0],
                    content_words[start + size - 1][0],
                )
            )

    tags = [None] * len(matches)
    for frequency, _, first, last in sorted(
        ngrams, key=lambda ngram: (-ngram[0], -ngram[1], ngram[2])
    ):
        if frequency == 0:
            break
        tag = "certain" if 2 * frequency >= len(samples) else "uncertain"
        if all(current in (None, tag) for current in tags[first : last + 1]):
            tags[first : last + 1] = [tag] * (last - first + 1)

    pieces = []
    text_position = 0
    for tag, run in groupby(range(len(matches)), key=lambda position: tags[position]):
        run = list(run)
        if tag is None:
            continue
        start, end = matches[run[0]].start(), matches[run[-1]].end()
        pieces.extend(
            [
                candidate_response[text_position:start],
                f"<{tag}>{candidate_response[start:end]}</{tag}>",
            ]
        )
        text_position = end
    pieces.append(candidate_response[text_position:])

    return "".join(pieces)


def postprocess_tagging_reply(reply: str, answer_marker: str | None) -> tuple[str, str]:
    """Split a tagging reply into the model's reasoning and its tagged response.

    With an ``answer_marker``, the reply is split at the last place it holds the
    marker: what follows is the tagged response and what precedes it the reasoning. A
    reply without the marker is the tagged response as a whole. The tagged response is
    then cleaned of the echoes of the prompt that PROMPT_ECHO_PATTERN matches and of
    the whitespace around it, so that a response which only echoes the prompt keeps
    the text of the response it tags. Cleaning a cleaned response, with no marker,
    leaves it as it is.

    Parameters
    ----------
    reply: str
        Text the tagging model replied with.
    answer_marker: str | None
        Text the prompt asks the model to start its final answer with; None when the
        prompt asks for the tagged response alone.

    Returns
    -------
    tuple[str, str]
        The reasoning, empty when the model gave none, and the cleaned tagged response.
    """
    reasoning, _, tagged_response = (
        reply.rpartition(answer_marker)
        if answer_marker is not None
        else ("", "", reply)
    )

    return reasoning.strip(), PROMPT_ECHO_PATTERN.sub("", tagged_response).strip()


def get_candidate_claims(
    records: list[dict],
    client: LLMClient,
    cache_path: str,
    args: argparse.Namespace,
) -> list[dict]:
    """List the claims of every item's candidate response, each located by its quote.

    The claims come from extract_candidate_claims(), run by the candidate claims model,
    --candidate-claims-model-identifier. They are cached by query, candidate response,
    model and a fingerprint of the prompt, token cap and the model's system prompt in
    defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS, if it has one, they were extracted with, the
    model under the cache's "extraction_model_identifier", and appended block by block,
    so that an interrupted run resumes and the claims of several models share the
    cache. With --replace-cache the cache is deleted first.

    Parameters
    ----------
    records: list[dict]
        Belief state records of the test items, carrying "query" and
        "candidate_response".
    client: LLMClient
        Client serving the candidate claims model.
    cache_path: str
        JSONL the claims are cached in.
    args: argparse.Namespace
        Run arguments, supplying the candidate claims model, the batch size and
        whether the cache is ignored or replaced.

    Returns
    -------
    list[dict]
        Per record, in the order given, its "claims", each with its "text", "quote",
        "start" and "end", and the "latency_ms", "truncated", "batch_api",
        "num_input_tokens" and "num_output_tokens" of the call that extracted them,
        the last two None for a cached row without token counts.
    """
    if args.replace_cache and os.path.exists(cache_path):
        os.remove(cache_path)
    # A model without a system prompt adds nothing to the cache key
    system_prompt = defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS.get(
        args.candidate_claims_model_identifier
    )
    claims_fingerprint = fingerprint(
        CANDIDATE_CLAIM_EXTRACTION_PROMPT,
        str(defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS),
        *([system_prompt] if system_prompt is not None else []),
    )
    keys = [
        (
            record["query"],
            record["candidate_response"],
            args.candidate_claims_model_identifier,
            claims_fingerprint,
        )
        for record in records
    ]
    cached = (
        read_cache(
            path=cache_path,
            key=lambda row: (
                row["query"],
                row["candidate_response"],
                row["extraction_model_identifier"],
                row["claims_fingerprint"],
            ),
        )
        if not args.ignore_cache
        else {}
    )
    pending = [index for index, key in enumerate(keys) if key not in cached]
    print(
        f"Reusing the claims of {len(records) - len(pending)} candidate response(s) "
        f"from '{cache_path}'; extracting {len(pending)} with "
        f"{args.candidate_claims_model_identifier}."
    )

    # A client using a Batch API extracts in larger blocks, each one job
    for block in batched(
        pending,
        defaults.shared.BATCH_API_BATCH_SIZE
        if client.use_batch_api
        else args.batch_size,
    ):
        rows = [
            {
                "query": records[index]["query"],
                "candidate_response": records[index]["candidate_response"],
                "extraction_model_identifier": args.candidate_claims_model_identifier,
                "claims_fingerprint": claims_fingerprint,
                **extracted,
            }
            for index, extracted in zip(
                block,
                extract_candidate_claims(
                    queries=[records[index]["query"] for index in block],
                    candidate_responses=[
                        records[index]["candidate_response"] for index in block
                    ],
                    model_identifier=args.candidate_claims_model_identifier,
                    client=client,
                    batch_size=len(block),
                ),
            )
        ]
        write_jsonl(path=cache_path, rows=rows, mode="a")
        cached.update((keys[index], row) for index, row in zip(block, rows))

    # Cached rows without token counts hold None
    return [
        {
            field: cached[key][field]
            for field in ("claims", "latency_ms", "truncated", "batch_api")
        }
        | {
            field: cached[key].get(field)
            for field in ("num_input_tokens", "num_output_tokens")
        }
        for key in keys
    ]


def tag_from_claim_choices(response: str, claims: list[dict], answer: str) -> str:
    """Tag the quote of every claim of a response with the tag chosen for it.

    The answer holds one line per claim, "<claim number> | certain" or
    "<claim number> | uncertain", numbered from 1 in the order of ``claims``, which
    CHOICE_LINE_PATTERN reads whatever punctuation surrounds the number and the tag.
    A claim without a readable choice, a number naming no claim, and a choice other
    than the two tags are left out, so that the claim's quote stays untagged; where a
    claim is chosen twice, the last choice counts.

    Parameters
    ----------
    response: str
        Untagged response the claims were extracted from.
    claims: list[dict]
        Claims the choices are about, each with the "start" and "end" of its quote in
        the response.
    answer: str
        The choices the model gave after FINAL_ANSWER_MARKER.

    Returns
    -------
    str
        The response with the quote of every claim with a choice wrapped in its tag,
        as insert_claim_tags() wraps them.
    """
    tags = {
        int(number) - 1: tag.lower()
        for number, tag in CHOICE_LINE_PATTERN.findall(answer)
    }

    return insert_claim_tags(
        response=response,
        claims=[
            claim | {"tag": tags[index]}
            for index, claim in enumerate(claims)
            if index in tags
        ],
    )


def release_local_models(clients: list[LLMClient]) -> None:
    """Unload the local models of some clients, which load them again when next asked.

    Two local models do not fit on the GPU together: vLLM claims most of its memory for
    one, and training needs it whole.

    Parameters
    ----------
    clients: list[LLMClient]
        Clients whose local models are unloaded; API clients are left alone.

    Returns
    -------
    None
    """
    for client in clients:
        if isinstance(client, LazyClient):
            client.release()


def tag_responses(
    queries: list[str],
    user_prompts: list[str],
    system_prompt: str,
    client: LLMClient,
    model_identifier: str,
    constrain_to: list[str] | None,
    answer_marker: str | None,
    cache_path: str | None,
    args: argparse.Namespace,
    fallback_cache_paths: list[str] = (),
    build_tagged_response: Callable[[int, str], str] | None = None,
) -> list[dict]:
    """Generate one tagged response per prompt, greedily, reusing cached ones.

    With a ``cache_path``, responses are cached by query, user prompt, system prompt
    and model, which together hold everything the response depends on (the user
    prompt holds the summary and the response to tag), and appended batch by batch so an
    interrupted run resumes. With --replace-cache the file is deleted first. Each is cached
    with the latency of the call that generated it, which a cached response keeps.
    A response missing from the cache is taken from the ``fallback_cache_paths`` when
    one of them holds it under the same key, and appended to the cache. Without a
    ``cache_path``, every response is generated and timed afresh.

    Every reply goes through postprocess_tagging_reply(), which splits off the
    reasoning before the ``answer_marker`` and cleans the tagged response; a cached
    tagged response is cleaned again as it is returned, so that it is cleaned the way
    a new one is.

    Parameters
    ----------
    queries: list[str]
        Query each prompt is about.
    user_prompts: list[str]
        User message per query, aligned with queries.
    system_prompt: str
        System prompt shared by every call.
    client: LLMClient
        Client serving the tagging model.
    model_identifier: str
        Model producing the tagged responses.
    constrain_to: list[str] | None
        Per query, the response a local model may only insert tags into; None lets
        the model generate freely.
    answer_marker: str | None
        Text the prompt asks the model to start its final answer with; None when the
        prompt asks for the tagged response alone.
    cache_path: str | None
        JSONL the tagged responses are cached in. None generates all of them anew
        and keeps none.
    args: argparse.Namespace
        Run arguments, supplying the batch size, the token budget and whether the
        cache is ignored or replaced.
    fallback_cache_paths: list[str]
        Further caches of tagged responses, e.g. those of runs with another number of
        samples, read when there is a ``cache_path`` and the cache is not ignored.
    build_tagged_response: Callable[[int, str], str] | None
        Builds the tagged response from the index of its query and the answer the
        model gave after the ``answer_marker``, which is then kept as "answer", and
        builds it again from the cached answer of a cached response; None when that
        answer is the tagged response itself.

    Returns
    -------
    list[dict]
        One row per query, in the order given, holding the tagged response under
        "tagged_response", the reasoning the model gave before it under "reasoning"
        (empty when it gave none), the milliseconds the tagging call took under
        "latency_ms", whether the reply was cut off at its token cap under
        "truncated", whether the call was part of a Batch API job, whose time
        its latency is a share of, under "batch_api", and the tokens of its prompt
        and reply, hidden reasoning included, under "num_input_tokens" and
        "num_output_tokens" (None in cached rows without them).
    """
    prompt_fingerprint = fingerprint(system_prompt, model_identifier)
    if args.replace_cache and cache_path is not None and os.path.exists(cache_path):
        os.remove(cache_path)
    cached = (
        read_cache(
            path=cache_path,
            key=lambda record: (
                record["query"],
                record["user_prompt"],
                record.get("prompt_fingerprint"),
            ),
        )
        if cache_path is not None and not args.ignore_cache
        else {}
    )
    keys = [
        (query, user_prompt, prompt_fingerprint)
        for query, user_prompt in zip(queries, user_prompts)
    ]
    if cache_path is not None and not args.ignore_cache:
        borrowed = {}
        for fallback_path in fallback_cache_paths:
            fallback = read_cache(
                path=fallback_path,
                key=lambda record: (
                    record["query"],
                    record["user_prompt"],
                    record.get("prompt_fingerprint"),
                ),
            )
            borrowed.update(
                (key, fallback[key])
                for key in keys
                if key not in cached and key not in borrowed and key in fallback
            )
        if borrowed:
            print(
                f"Copying {len(borrowed)} tagged response(s) from "
                f"{len(fallback_cache_paths)} sibling cache(s) into '{cache_path}'."
            )
            write_jsonl(path=cache_path, rows=list(borrowed.values()), mode="a")
            cached.update(borrowed)
    pending = [index for index, key in enumerate(keys) if key not in cached]
    print(
        f"Reusing {len(queries) - len(pending)} cached tagged response(s)"
        + (f" from '{cache_path}'" if cache_path is not None else "")
        + f"; generating {len(pending)} with {model_identifier}."
    )

    # A client using a Batch API tags in larger blocks, each one job
    for block in tqdm(
        list(
            batched(
                pending,
                defaults.shared.BATCH_API_BATCH_SIZE
                if client.use_batch_api
                else args.batch_size,
            )
        ),
        desc="Tagging",
        unit="batch",
    ):
        results = client.complete_batch(
            messages=[[{"role": "user", "content": user_prompts[i]}] for i in block],
            model_identifier=model_identifier,
            temperature=0.0,
            max_tokens=args.tagging_max_tokens,
            system=system_prompt,
            # Only the local client can constrain its decoding
            **(
                {"constrain_to": [constrain_to[i] for i in block]}
                if constrain_to is not None
                else {}
            ),
        )
        rows = []
        for i, result in zip(block, results):
            reasoning, answer = postprocess_tagging_reply(
                reply=result.text, answer_marker=answer_marker
            )
            rows.append(
                {
                    "query": queries[i],
                    "user_prompt": user_prompts[i],
                    **(
                        {
                            "tagged_response": build_tagged_response(i, answer),
                            "answer": answer,
                        }
                        if build_tagged_response is not None
                        else {"tagged_response": answer}
                    ),
                    "reasoning": reasoning,
                    "prompt_fingerprint": prompt_fingerprint,
                    "tagging_model_identifier": model_identifier,
                    "latency_ms": result.latency_ms,
                    "truncated": result.truncated,
                    "batch_api": result.batch_api,
                    "num_input_tokens": result.num_input_tokens,
                    "num_output_tokens": result.num_output_tokens,
                }
            )
        if cache_path is not None:
            write_jsonl(path=cache_path, rows=rows, mode="a")
        detect_canaries(records=rows)
        cached.update(
            ((row["query"], row["user_prompt"], prompt_fingerprint), row)
            for row in rows
        )

    # A tagged response built from the answer is built again, so that it is built the
    # way a new one is; any other is cleaned again
    return [
        cached[key]
        | {
            "tagged_response": build_tagged_response(index, cached[key]["answer"])
            if build_tagged_response is not None
            else postprocess_tagging_reply(
                reply=cached[key]["tagged_response"], answer_marker=None
            )[1]
        }
        for index, key in enumerate(keys)
    ]


def build_tagging_contexts(
    records: list[dict],
    context: str,
    system_prompt: str,
    user_prompts: list[str],
    provider: str,
    model_identifier: str,
    args: argparse.Namespace,
) -> list[str]:
    """What u_tagging or u_choice decides from, per record, cut to fit the context window.

    With --tagging-context "summary" it is the belief state summary, as it is. With
    "claims" it is the unique claims of the record's samples, one per line and each
    followed by its support in parentheses, from the best supported; claims of the same
    text, up to case and a closing full stop, are one claim supported by the samples of
    all of them, as stated_claims() merges them, but unlike there none is left out for
    its support. With "samples" it is the stochastic samples, numbered, in their order.

    The claims or samples are cut, whole lines from the end, so that the prompt and the
    reply fit the tagging model's context window: defaults.u_tagging.TAGGING_CONTEXT_WINDOWS for an
    API model, the maximum positions of its configuration for a local one, less the
    system prompt, the rest of the user prompt, --tagging-max-tokens and
    defaults.u_tagging.TAGGING_CONTEXT_MARGIN_TOKENS. A local model's tokens are counted with its
    tokenizer, an API model's estimated as defaults.u_tagging.API_CHARACTERS_PER_TOKEN characters
    each. A line saying how many were left out closes a cut context, and a first line
    that alone does not fit is cut off within its text.

    Parameters
    ----------
    records: list[dict]
        Belief state records, with their "summary", "claims" and "samples".
    context: str
        What to decide from: "summary", "claims" or "samples".
    system_prompt: str
        System prompt of the tagging call.
    user_prompts: list[str]
        Per record, its user prompt with an empty context, whose tokens the context
        has to fit beside.
    provider: str
        Provider of the tagging model.
    model_identifier: str
        Tagging model.
    args: argparse.Namespace
        Run arguments, supplying --tagging-max-tokens.

    Returns
    -------
    list[str]
        Per record, in the order given, the context to put into its user prompt.
    """
    if context == "summary":
        return [record["summary"] for record in records]

    if provider == "huggingface":
        tokenizer = AutoTokenizer.from_pretrained(model_identifier)
        config = AutoConfig.from_pretrained(model_identifier)
        # A vision-language model such as Ministral 3 keeps its window in the
        # configuration of its text model
        context_window = getattr(config, "max_position_embeddings", None) or (
            config.text_config.max_position_embeddings
        )

        def count_tokens(text: str) -> int:
            return len(tokenizer.encode(text, add_special_tokens=False))

    else:
        if model_identifier not in defaults.u_tagging.TAGGING_CONTEXT_WINDOWS:
            raise ValueError(
                f"No context window known for {model_identifier}: add it to "
                "defaults.u_tagging.TAGGING_CONTEXT_WINDOWS."
            )
        context_window = defaults.u_tagging.TAGGING_CONTEXT_WINDOWS[model_identifier]

        def count_tokens(text: str) -> int:
            return math.ceil(len(text) / defaults.u_tagging.API_CHARACTERS_PER_TOKEN)

    budget_base = (
        context_window
        - count_tokens(system_prompt)
        - args.tagging_max_tokens
        - defaults.u_tagging.TAGGING_CONTEXT_MARGIN_TOKENS
    )
    contexts, num_cut = [], 0
    for record, user_prompt in zip(records, user_prompts):
        if context == "claims":
            supporting_samples = {}
            for claim in record["claims"] or []:
                supporting_samples.setdefault(
                    claim["text"].strip().rstrip(".").casefold(), (claim["text"], set())
                )[1].update(claim["supporting_sample_indices"])
            num_stochastic = max(
                sum(not sample.get("is_candidate") for sample in record["samples"]), 1
            )
            lines = [
                f"- {text} ({support:.2f})"
                for support, text in sorted(
                    (
                        (len(indices) / num_stochastic, text)
                        for text, indices in supporting_samples.values()
                    ),
                    reverse=True,
                )
            ] or ["The samples make no claim."]
        else:
            stochastic = sorted(
                (s for s in record["samples"] if not s.get("is_candidate")),
                key=lambda sample: sample["index"],
            )
            lines = [
                f"Sample {number}: {sample['text']}"
                for number, sample in enumerate(stochastic, start=1)
            ]

        budget = budget_base - count_tokens(user_prompt)
        kept, used = [], 0
        for line in lines:
            # Each line follows a newline
            line_tokens = count_tokens(line) + 1
            if used + line_tokens > budget:
                break
            kept.append(line)
            used += line_tokens
        if len(kept) < len(lines):
            num_cut += 1
            if not kept:
                # Characters per token of the line, to cut it to the budget
                characters = int(
                    len(lines[0]) * budget / max(count_tokens(lines[0]), 1)
                )
                kept = [lines[0][: max(characters, 0)] + " [cut off]"]
            num_left_out = len(lines) - len(kept)
            kept.append(
                f"[{num_left_out} more {'claim' if context == 'claims' else 'sample'}"
                "(s) left out to fit the context window]"
            )
        contexts.append("\n" + "\n".join(kept))

    if num_cut:
        print(
            f"Cut the {context} of {num_cut} of {len(records)} item(s) to fit the "
            f"{context_window}-token context window of {model_identifier}."
        )
    return contexts


def choose_tags(
    records: list[dict],
    claims_client: LLMClient,
    choice_client: LLMClient,
    model_identifier: str,
    run_dir: str,
    cache_name: str,
    args: argparse.Namespace,
    context: str = "summary",
) -> list[dict]:
    """Tag every candidate response the way u_choice does, reusing cached steps.

    The candidate claims model, --candidate-claims-model-identifier, lists the claims
    of each candidate response with their quotes, through get_candidate_claims(),
    cached in <run_dir>/candidate_claims.jsonl; those it located are added to the
    record as "candidate_claims", with "candidate_claims_latency_ms",
    "candidate_claims_batch_api", "candidate_claims_num_input_tokens",
    "candidate_claims_num_output_tokens" and the model as
    "candidate_claims_model_identifier".
    The tagging model then chooses certain or uncertain for each from the belief state,
    without reasoning, and the quote of every claim is tagged with its choice. What it
    decides from is the summary, the unique claims or the samples, by ``context``, cut
    to fit its context window by build_tagging_contexts().

    Parameters
    ----------
    records: list[dict]
        Belief state records, carrying "query", "summary" and "candidate_response";
        changed in place.
    claims_client: LLMClient
        Client serving the candidate claims model.
    choice_client: LLMClient
        Client serving the tagging model, asked for no reasoning when it is an API
        model.
    model_identifier: str
        Tagging model making the choices.
    run_dir: str
        Directory of the split run the caches live in.
    cache_name: str
        Name of the cache of the choices, in <run_dir>/tagged/, without its extension.
    args: argparse.Namespace
        Run arguments.
    context: str
        What the tagging model decides from: "summary", "claims" or "samples".

    Returns
    -------
    list[dict]
        One row per record, as tag_responses() returns them, the choices under
        "answer".
    """
    for record, extracted in zip(
        records,
        get_candidate_claims(
            records=records,
            client=claims_client,
            cache_path=os.path.join(run_dir, "candidate_claims.jsonl"),
            args=args,
        ),
    ):
        record["candidate_claims"] = [
            claim for claim in extracted["claims"] if claim["start"] is not None
        ]
        record["candidate_claims_latency_ms"] = extracted["latency_ms"]
        record["candidate_claims_batch_api"] = extracted["batch_api"]
        record["candidate_claims_num_input_tokens"] = extracted["num_input_tokens"]
        record["candidate_claims_num_output_tokens"] = extracted["num_output_tokens"]
        record["candidate_claims_model_identifier"] = (
            args.candidate_claims_model_identifier
        )

    prompt_fields = [
        {
            "query": record["query"],
            "original_response": record["candidate_response"],
            "claims": "\n".join(
                f'{number}. {claim["text"]} (quote: "{claim["quote"]}")'
                for number, claim in enumerate(record["candidate_claims"], start=1)
            )
            or "(none)",
        }
        for record in records
    ]
    contexts = build_tagging_contexts(
        records=records,
        context=context,
        system_prompt=CHOICE_TAGGING_SYSTEM_PROMPTS[context],
        user_prompts=[
            CHOICE_TAGGING_USER_PROMPTS[context].format(belief_state="", **fields)
            for fields in prompt_fields
        ],
        provider=args.tagging_provider,
        model_identifier=model_identifier,
        args=args,
    )
    return tag_responses(
        queries=[record["query"] for record in records],
        user_prompts=[
            CHOICE_TAGGING_USER_PROMPTS[context].format(
                belief_state=belief_state, **fields
            )
            for fields, belief_state in zip(prompt_fields, contexts)
        ],
        system_prompt=CHOICE_TAGGING_SYSTEM_PROMPTS[context],
        client=choice_client,
        model_identifier=model_identifier,
        # The model writes its choices, not the response, so nothing constrains it
        # to the response
        constrain_to=None,
        # The reply is the choices alone, with no reasoning before them
        answer_marker=None,
        cache_path=os.path.join(run_dir, "tagged", f"{cache_name}.jsonl"),
        args=args,
        build_tagged_response=lambda index, answer: tag_from_claim_choices(
            response=records[index]["candidate_response"],
            claims=records[index]["candidate_claims"],
            answer=answer,
        ),
    )


class PredictionPrinter(TrainerCallback):
    """Print validation examples with the model's prediction after every evaluation.

    The prediction is decoded greedily and without the grammar constraint of
    inference, so it shows what the model has learnt on its own.
    """

    def __init__(self, eval_datasets: dict[str, Dataset], tokenizer, num_examples: int):
        """Keep what the printed examples are drawn from.

        Parameters
        ----------
        eval_datasets: dict[str, Dataset]
            Validation datasets by name, carrying "input_ids", "num_prompt_tokens",
            "query", "candidate_response" and "tagged_response".
        tokenizer: PreTrainedTokenizerBase
            Tokenizer of the model, to decode its predictions.
        num_examples: int
            Examples printed per validation dataset.
        """
        self.eval_datasets = eval_datasets
        self.tokenizer = tokenizer
        self.num_examples = num_examples

    def on_evaluate(self, args, state, control, model=None, metrics=None, **kwargs):
        """Print the first examples of the dataset just evaluated.

        Parameters
        ----------
        args: TrainingArguments
            Training arguments of the Trainer.
        state: TrainerState
            Training state, giving the step.
        control: TrainerControl
            Training control of the Trainer, left as it is.
        model: PreTrainedModel
            Model being trained.
        metrics: dict
            Metrics of the evaluation, whose keys "eval_<dataset>_loss" name the
            dataset.
        **kwargs
            Further objects the Trainer passes, unused.

        Returns
        -------
        None
        """
        name = next(
            key.removeprefix("eval_").removesuffix("_loss")
            for key in metrics
            if key.endswith("_loss")
        )
        dataset = self.eval_datasets[name]
        for example in dataset.select(range(min(self.num_examples, len(dataset)))):
            num_prompt_tokens = example["num_prompt_tokens"]
            with torch.no_grad():
                output_ids = model.generate(
                    input_ids=torch.tensor(
                        [example["input_ids"][:num_prompt_tokens]], device=model.device
                    ),
                    max_new_tokens=len(example["input_ids"]) - num_prompt_tokens + 32,
                    do_sample=False,
                    pad_token_id=self.tokenizer.pad_token_id,
                )
            prediction = self.tokenizer.decode(
                output_ids[0][num_prompt_tokens:], skip_special_tokens=True
            )
            print(
                f"\n[step {state.global_step}, validation {name}]\n"
                f"Question:   {example['query']}\n"
                f"Response:   {example['candidate_response']}\n"
                f"Target:     {example['tagged_response']}\n"
                f"Prediction: {prediction}"
            )


class WeightedLossTrainer(Trainer):
    """Trainer whose causal language modelling loss weighs every target token."""

    def _get_num_items_in_batch(
        self, batch_samples: list, device: torch.device
    ) -> torch.Tensor | int | None:
        """Sum the loss weights of the label tokens of every batch of an optimizer step.

        The Trainer's own count of label tokens, scaled by their mean loss weight, so
        that its handling of several devices carries over.

        Parameters
        ----------
        batch_samples: list
            Batches accumulated into the optimizer step, carrying "labels" and
            "loss_weights".
        device: torch.device
            Device the count is placed on.

        Returns
        -------
        torch.Tensor | int | None
            Summed loss weight of the label tokens, or None when the Trainer does not
            count them.
        """
        num_items_in_batch = super()._get_num_items_in_batch(
            batch_samples=batch_samples, device=device
        )
        if num_items_in_batch is None:
            return None
        num_label_tokens = sum(
            batch["labels"].ne(-100).sum() for batch in batch_samples
        )
        total_weight = sum(
            (batch["loss_weights"] * batch["labels"].ne(-100)).sum()
            for batch in batch_samples
        )
        return num_items_in_batch * (total_weight / num_label_tokens).item()

    def compute_loss(
        self,
        model: torch.nn.Module,
        inputs: dict[str, torch.Tensor],
        return_outputs: bool = False,
        num_items_in_batch: torch.Tensor | int | None = None,
    ) -> torch.Tensor | tuple[torch.Tensor, object]:
        """Compute the cross-entropy of every label token, weighted by its loss weight.

        The weighted sum is divided by the summed loss weight of the label tokens, those
        of every batch accumulated into the optimizer step when the Trainer counts them:
        a weighted mean, whose scale the weights leave as it is, such that they only
        shift the share of the loss on the tokens of every tag.

        Parameters
        ----------
        model: torch.nn.Module
            Model to compute the loss of.
        inputs: dict[str, torch.Tensor]
            Batch with "input_ids", "attention_mask", "labels", -100 where no loss
            is computed, and "loss_weights", one per token.
        return_outputs: bool
            Whether to return the model's outputs along with the loss.
        num_items_in_batch: torch.Tensor | int | None
            Summed loss weight of the label tokens of every batch of the optimizer
            step, or None to divide by that of this batch.

        Returns
        -------
        torch.Tensor | tuple[torch.Tensor, object]
            The loss, and the model's outputs if return_outputs is set.
        """
        # Each position predicts the next token
        labels = inputs.pop("labels")[:, 1:]
        loss_weights = inputs.pop("loss_weights")[:, 1:]
        # Logits only at the positions predicting a label token of some example of the
        # batch: over a vocabulary of ~250k, those of every position of a batch of 8
        # examples of 1k tokens take ~4 GB, and as much again several times over in
        # float32 for the cross-entropy and its gradient
        keep = labels.ne(-100).any(dim=0).nonzero().squeeze(-1)
        outputs = model(**inputs, logits_to_keep=keep)
        labels, loss_weights = labels[:, keep], loss_weights[:, keep]
        token_losses = torch.nn.functional.cross_entropy(
            outputs.logits.float().flatten(0, 1),
            labels.flatten(),
            ignore_index=-100,
            reduction="none",
        ).view_as(labels)
        if num_items_in_batch is None:
            num_items_in_batch = (loss_weights * labels.ne(-100)).sum()
        loss = (token_losses * loss_weights).sum() / torch.as_tensor(
            num_items_in_batch, device=token_losses.device
        )
        return (loss, outputs) if return_outputs else loss


def finetune_tagging_model(
    train_examples: list[dict],
    validation_examples: dict[str, list[dict]],
    save_dir: str,
    wandb_settings: dict,
    args: argparse.Namespace,
    hub_repo_id: str | None = None,
    pushed=None,
) -> None:
    """Train the amortized tagging model on u_choice's tagged responses with LoRA SFT.

    Each example is the amortized tagging prompt, the question and the candidate
    response alone, without the belief state, as input, and u_choice's tagged response
    as target; the loss covers the target tokens only. How many certain and uncertain
    tags the train examples hold, and how many tokens spell them, is printed before
    training; with --sft-balance-tags, the loss on those tokens is weighted by
    sklearn's balanced class weight of their tag, so that both tags weigh as much in
    total, while every other token weighs 1. A tagged response whose text,
    tags removed, differs from the candidate response is left out, since it would
    teach rewording rather than tagging. Training runs on the Hugging Face Trainer
    for --sft-num-steps steps, cycling through the train examples, at a learning rate
    warmed up over the first 10% of the steps and then decayed on a cosine. It logs
    the train loss every step to Weights & Biases, as wandb_settings say,
    and the loss on every validation dataset, each on its own, every
    --sft-validation-interval steps from --sft-validation-delay on, and after the last
    step; after every evaluation, the first --num-printed-predictions examples of the
    dataset are printed with the model's prediction. The adapter is merged into the
    weights. With hub_repo_id, the merged model and the tokenizer are pushed to that
    private repository, which is deleted and made anew so that no file of an earlier
    model stays, and are saved to ``save_dir`` only when the push failed or
    --save-amortized-model asks for it; a pushed model is tested from the repository.
    Without hub_repo_id they are saved to ``save_dir``. Either local backend loads the
    model from there as a model of its own.

    Parameters
    ----------
    train_examples: list[dict]
        Examples of the train splits of every train dataset, merged, each carrying
        "query", "candidate_response" and u_choice's "tagged_response".
    validation_examples: dict[str, list[dict]]
        Examples of the validation split per train dataset, by its name, shaped like
        train_examples; each dataset is evaluated and logged on its own.
    save_dir: str
        Directory the merged model and tokenizer are written to.
    wandb_settings: dict
        Weights & Biases "project", "entity" and "group", the name of the model, which
        groups its training run with its test runs.
    args: argparse.Namespace
        Run arguments, supplying the base model, the SFT and LoRA hyperparameters and
        --sft-max-num-tokens, which bounds the length of the examples.
    hub_repo_id: str | None
        Hugging Face repository the model is pushed to before it is saved; None
        pushes nothing. The token is the environment's HF_TOKEN, or else that of
        `hf auth login`.
    pushed: multiprocessing.sharedctypes.Synchronized | None
        Shared flag, set to 1 once the push succeeded, which tells the parent process
        whether the model is on the Hub; None when nothing is pushed.

    Returns
    -------
    None
    """
    # Longest example, prompt and target together
    max_length = args.sft_max_num_tokens
    tokenizer = AutoTokenizer.from_pretrained(args.amortized_model_identifier)
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    def encode(examples: list[dict], name: str) -> Dataset:
        """Tokenize the examples that keep the candidate response's text.

        The prompt tokens are those the local clients build at inference; the loss is
        computed on the target tokens, the tagged response and the end-of-sequence
        token, those --sft-loss-on picks of them: every one ("all"); only those that
        hold part of a tag ("tags"); or those and the first token of every word, where
        the model decides between a tag and the next word, so that it also learns
        where not to tag ("decisions"). Every example longer than --sft-max-num-tokens
        tokens is left out, and how many were is printed.

        Parameters
        ----------
        examples: list[dict]
            Examples carrying "query", "candidate_response" and "tagged_response".
        name: str
            Name of the examples, for the printed count.

        Returns
        -------
        Dataset
            "input_ids", "attention_mask" and "labels" per kept example, and its
            "token_tags", the tag every token spells part of, "certain" or
            "uncertain", or "" outside the tags, "num_prompt_tokens", "query",
            "candidate_response" and "tagged_response", which the Trainer drops
            before the model sees them.
        """
        kept = [
            example
            for example in examples
            if " ".join(TAG_PATTERN.sub("", example["tagged_response"]).split())
            == " ".join(example["candidate_response"].split())
        ]
        print(
            f"{name}: {len(kept)} of {len(examples)} tagged response(s) kept; the "
            "rest changed the response's text."
        )
        rows = []
        num_too_long = 0
        for example in kept:
            prompt_ids = tokenizer.apply_chat_template(
                [
                    {"role": "system", "content": AMORTIZED_TAGGING_SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": AMORTIZED_TAGGING_USER_PROMPT.format(
                            query=example["query"],
                            original_response=example["candidate_response"],
                        ),
                    },
                ],
                add_generation_prompt=True,
                tokenize=True,
                return_dict=False,
                enable_thinking=False,
            )
            tagged = example["tagged_response"]
            encoding = tokenizer(
                tagged, add_special_tokens=False, return_offsets_mapping=True
            )
            target_ids = encoding["input_ids"] + [tokenizer.eos_token_id]
            # The tag every character belongs to, "certain" or "uncertain", opening or
            # closing, and that of the first tag every target token spells part of
            character_tags = [""] * len(tagged)
            for match in TAG_PATTERN.finditer(tagged):
                character_tags[match.start() : match.end()] = [
                    match.group().strip("</>").lower()
                ] * len(match.group())
            target_tags = [
                next((tag for tag in character_tags[start:end] if tag), "")
                for start, end in encoding["offset_mapping"]
            ] + [""]
            if args.sft_loss_on == "all":
                target_labels = list(target_ids)
            else:
                # Characters inside a tag, and, for "decisions", the first character
                # of every word: at the start, after whitespace or after a tag
                in_tag = [False] * len(tagged)
                for match in TAG_PATTERN.finditer(tagged):
                    in_tag[match.start() : match.end()] = [True] * len(match.group())
                decides = [
                    in_tag[position]
                    or (
                        args.sft_loss_on == "decisions"
                        and not character.isspace()
                        and (
                            position == 0
                            or tagged[position - 1].isspace()
                            or in_tag[position - 1]
                        )
                    )
                    for position, character in enumerate(tagged)
                ]
                # A token counts when any character it spells does; the
                # end-of-sequence token is learnt with "decisions" only
                target_labels = [
                    token if any(decides[start:end]) else -100
                    for token, (start, end) in zip(
                        encoding["input_ids"], encoding["offset_mapping"]
                    )
                ] + [
                    tokenizer.eos_token_id if args.sft_loss_on == "decisions" else -100
                ]
            if len(prompt_ids) + len(target_ids) > max_length:
                num_too_long += 1
                continue
            input_ids = prompt_ids + target_ids
            rows.append(
                {
                    "input_ids": input_ids,
                    "attention_mask": [1] * len(input_ids),
                    "labels": [-100] * len(prompt_ids) + target_labels,
                    "token_tags": [""] * len(prompt_ids) + target_tags,
                    "num_prompt_tokens": len(prompt_ids),
                    **{
                        key: example[key]
                        for key in ("query", "candidate_response", "tagged_response")
                    },
                }
            )
        print(
            f"{name}: {num_too_long} example(s) of more than {max_length} tokens left "
            "out."
        )
        return Dataset.from_list(rows)

    train_dataset = encode(examples=train_examples, name="train")
    # Datasets without a kept example are not evaluated
    eval_datasets = {
        name: dataset
        for name, examples in validation_examples.items()
        if len(dataset := encode(examples=examples, name=f"validation {name}"))
    }

    # How often each tag occurs in the train examples, counted in tags and in the
    # tokens spelling them, and the weight of the loss on those tokens: with
    # --sft-balance-tags, sklearn's balanced class weight of its tag, such that both
    # tags weigh as much in total, and 1 otherwise, as for every other token
    num_tags = {
        tag: sum(
            len(re.findall(f"<{tag}>", tagged, flags=re.IGNORECASE))
            for tagged in train_dataset["tagged_response"]
        )
        for tag in TAGS
    }
    tag_tokens = [tag for tags in train_dataset["token_tags"] for tag in tags if tag]
    present_tags = np.array([tag for tag in TAGS if tag in tag_tokens])
    tag_weights = {tag: 1.0 for tag in TAGS}
    if args.sft_balance_tags and len(present_tags):
        tag_weights |= dict(
            zip(
                present_tags,
                compute_class_weight(
                    class_weight="balanced", classes=present_tags, y=tag_tokens
                ).tolist(),
            )
        )
    print("Tags in the train examples:")
    for tag in TAGS:
        print(
            f"  {tag:<10} {num_tags[tag]:>6} tags "
            f"({num_tags[tag] / max(sum(num_tags.values()), 1):.1%}), "
            f"{tag_tokens.count(tag):>7} tokens "
            f"({tag_tokens.count(tag) / max(len(tag_tokens), 1):.1%}), "
            f"loss weight {tag_weights[tag]:.3f}"
        )

    def weigh(row: dict) -> dict:
        """Weigh the loss on every token of an example by its tag.

        Parameters
        ----------
        row: dict
            Encoded example carrying "token_tags".

        Returns
        -------
        dict
            Its "loss_weights", that of its tag for a token of a tag and 1 for every
            other token.
        """
        return {
            "loss_weights": [tag_weights.get(tag, 1.0) for tag in row["token_tags"]]
        }

    train_dataset = train_dataset.map(weigh)
    eval_datasets = {
        name: dataset.map(weigh) for name, dataset in eval_datasets.items()
    }

    model = AutoModelForCausalLM.from_pretrained(
        args.amortized_model_identifier, dtype=torch.bfloat16, device_map="auto"
    )
    model = get_peft_model(
        model,
        LoraConfig(
            r=args.lora_rank,
            lora_alpha=args.lora_alpha,
            lora_dropout=args.lora_dropout,
            target_modules=args.lora_target_modules,
            bias="none",
            task_type="CAUSAL_LM",
        ),
    )

    wandb.init(
        **wandb_settings,
        job_type="train",
        name=f"{wandb_settings['group']}/train",
        config=vars(args)
        | {
            "num_train_examples": len(train_dataset),
            **{f"num_train_{tag}_tags": num_tags[tag] for tag in TAGS},
            **{f"loss_weight_{tag}": tag_weights[tag] for tag in TAGS},
            **{
                f"num_validation_examples_{name}": len(dataset)
                for name, dataset in eval_datasets.items()
            },
        },
    )
    seq2seq_collator = DataCollatorForSeq2Seq(
        tokenizer=tokenizer,
        # To the longest example of the batch, at most max_length long
        padding="longest",
        label_pad_token_id=-100,
    )

    def collate(features: list[dict]) -> dict[str, torch.Tensor]:
        """Pad a batch of examples, their loss weights as their labels.

        Parameters
        ----------
        features: list[dict]
            Examples carrying "input_ids", "attention_mask", "labels" and
            "loss_weights".

        Returns
        -------
        dict[str, torch.Tensor]
            The padded batch, its "loss_weights" 0 at the padding.
        """
        loss_weights = [feature.pop("loss_weights") for feature in features]
        batch = seq2seq_collator(features)
        num_padded = [
            batch["labels"].shape[1] - len(weights) for weights in loss_weights
        ]
        batch["loss_weights"] = torch.tensor(
            [
                weights + [0.0] * padding
                if tokenizer.padding_side == "right"
                else [0.0] * padding + weights
                for weights, padding in zip(loss_weights, num_padded)
            ]
        )
        return batch

    trainer = WeightedLossTrainer(
        model=model,
        args=TrainingArguments(
            output_dir=save_dir,
            # The loss weights kept in the batches, which the Trainer passes on to
            # compute_loss along with the labels
            label_names=["labels", "loss_weights"],
            # Evaluation keeps the loss alone, not the logits of every validation
            # example, which over the vocabulary would fill the GPU
            prediction_loss_only=True,
            # As many passes over the train examples as the steps take
            max_steps=args.sft_num_steps,
            lr_scheduler_type="cosine",
            warmup_steps=int(0.1 * args.sft_num_steps),
            per_device_train_batch_size=args.sft_batch_size,
            per_device_eval_batch_size=args.sft_batch_size,
            learning_rate=args.sft_learning_rate,
            weight_decay=args.sft_weight_decay,
            max_grad_norm=1.0,
            bf16=torch.cuda.is_available(),
            # Activations recomputed in the backward pass rather than kept: kept, they
            # take ~13 MB per token for a 9B model, ~60 GB for an example of 4.5k tokens
            gradient_checkpointing=True,
            gradient_checkpointing_kwargs={"use_reentrant": False},
            gradient_accumulation_steps=4,
            logging_steps=1,
            eval_strategy="steps" if eval_datasets else "no",
            # Evaluated at every multiple of the interval from the delay on
            eval_steps=args.sft_validation_interval,
            eval_delay=args.sft_validation_delay,
            save_strategy="no",
            report_to=["wandb"],
            seed=args.seed,
        ),
        train_dataset=train_dataset,
        # One loss per dataset, logged as eval/<dataset>_loss
        eval_dataset=eval_datasets or None,
        data_collator=collate,
        callbacks=[
            PredictionPrinter(
                eval_datasets=eval_datasets,
                tokenizer=tokenizer,
                num_examples=args.num_printed_predictions,
            )
        ],
    )
    trainer.train()
    # The last step, unless the schedule evaluated it already
    if eval_datasets and (
        args.sft_num_steps % args.sft_validation_interval
        or args.sft_num_steps < args.sft_validation_delay
    ):
        trainer.evaluate()
    wandb.finish()

    # The adapter merged into the weights, so that the vLLM backend, which constrains
    # its decoding with a grammar, loads it like any other model
    model = trainer.model.merge_and_unload()
    if hub_repo_id is not None:
        try:
            hub_api = HfApi()
            hub_api.delete_repo(repo_id=hub_repo_id, missing_ok=True)
            hub_api.create_repo(repo_id=hub_repo_id, private=True)
            commit_message = f"Amortized tagging model of {wandb_settings['group']}"
            model.push_to_hub(repo_id=hub_repo_id, commit_message=commit_message)
            tokenizer.push_to_hub(repo_id=hub_repo_id, commit_message=commit_message)
            pushed.value = 1
            print(f"Pushed the amortized tagging model to '{hub_repo_id}'.")
        except Exception as error:
            print(
                f"Pushing the amortized tagging model to '{hub_repo_id}' failed "
                f"({type(error).__name__}: {error}); it is kept on disk in "
                f"'{save_dir}'."
            )
    # A pushed model is not written to disk, so that a run killed before its end
    # leaves no copy behind; it is tested from the Hub
    if pushed is None or not pushed.value or args.save_amortized_model:
        model.save_pretrained(save_dir)
        tokenizer.save_pretrained(save_dir)
        print(f"Saved the amortized tagging model to '{save_dir}'.")


def collect_latencies(
    record: dict,
    upstream_steps: tuple[str, ...],
    tagging: dict,
) -> dict:
    """Gather the latencies and token counts of the steps that produced one tagged
    response.

    Parameters
    ----------
    record: dict
        Belief state record of the item, carrying the latency of each of its samples
        under "samples", "claim_extraction_latency_ms" and "summary_latency_ms", with
        u_choice "candidate_claims_latency_ms", and
        the direct baseline's row, whose call wrote the candidate response, under
        "baselines"; each next to whether it came from a Batch API job and the tokens
        of its prompt and reply.
    upstream_steps: tuple[str, ...]
        Steps before tagging that the approach ran, out of "candidate_response",
        "samples", "claim_extraction", "summary" and "candidate_claims".
    tagging: dict
        Row of the tagged response, with the "latency_ms" of the tagging call and,
        when a model was called, its "batch_api", "num_input_tokens" and
        "num_output_tokens".

    Returns
    -------
    dict
        "latencies_ms", the milliseconds per step: a number for every step but
        "samples", which is a list with one entry per stochastic sample. "tagging"
        comes on top of the upstream steps. A step without a timed call is left out.
        "latencies_batch_api", per step of "latencies_ms", whether its latency is a
        share of a Batch API job's time, for "samples" whether any of theirs is;
        None when not known. "num_input_tokens" and "num_output_tokens", per step of
        "latencies_ms", the tokens of its prompt and of its reply, hidden reasoning
        included, as the provider or the local tokenizer counted them, shaped as
        "latencies_ms" is; None where not known.
    """
    # A candidate response a samples set cached before holds is not a sample
    samples = [
        sample
        for sample in record["samples"]
        if not sample["is_candidate"] and sample.get("latency_ms") is not None
    ]
    direct = record["baselines"]["direct"]
    # Per step, its latency, whether it came from a Batch API job, and the tokens of
    # its prompt and reply
    steps = {
        "candidate_response": (
            direct.get("latency_ms"),
            direct.get("batch_api"),
            direct.get("num_input_tokens"),
            direct.get("num_output_tokens"),
        ),
        "samples": (
            [sample["latency_ms"] for sample in samples],
            any(sample.get("batch_api") for sample in samples)
            if any(sample.get("batch_api") is not None for sample in samples)
            else None,
            [sample.get("num_input_tokens") for sample in samples],
            [sample.get("num_output_tokens") for sample in samples],
        ),
        **{
            step: tuple(
                record.get(f"{step}_{field}")
                for field in (
                    "latency_ms",
                    "batch_api",
                    "num_input_tokens",
                    "num_output_tokens",
                )
            )
            for step in ("claim_extraction", "summary", "candidate_claims")
        },
        "tagging": (
            tagging.get("latency_ms"),
            tagging.get("batch_api"),
            tagging.get("num_input_tokens"),
            tagging.get("num_output_tokens"),
        ),
    }
    timed = {
        step: steps[step]
        for step in (*upstream_steps, "tagging")
        if steps[step][0] not in (None, [])
    }

    return {
        key: {step: values[position] for step, values in timed.items()}
        for position, key in enumerate(
            (
                "latencies_ms",
                "latencies_batch_api",
                "num_input_tokens",
                "num_output_tokens",
            )
        )
    }


def get_silver_fingerprint(args: argparse.Namespace) -> str:
    """Condense how the silver tags of a response are made into a short identifier.

    Parameters
    ----------
    args: argparse.Namespace
        Run arguments, supplying the judge model.

    Returns
    -------
    str
        Fingerprint of the judge model, the Claimify prompts and token cap,
        the Jev model, its confidence threshold and question, and the support
        threshold of the certain tag.
    """
    return fingerprint(
        args.judge_model_identifier,
        CLAIMIFY_SELECTION_SYSTEM_PROMPT,
        CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT,
        CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT,
        CLAIMIFY_BATCH_INSTRUCTIONS,
        CLAIMIFY_QUOTE_INSTRUCTIONS,
        CLAIMIFY_USER_PROMPT,
        str(defaults.shared.CLAIMIFY_MAX_TOKENS_PER_SENTENCE),
        defaults.shared.JEV_MODEL_IDENTIFIER,
        str(defaults.u_tagging.JEV_SUPPORT_CONFIDENCE_THRESHOLD),
        JEV_CLAIM_SUPPORT_INSTRUCTIONS,
        json.dumps(JEV_CLAIM_SUPPORT_CRITERIA, sort_keys=True),
        str(defaults.u_tagging.CERTAIN_SUPPORT_THRESHOLD),
    )


def silver_tag_candidates(
    records: list[dict],
    extraction_client: LLMClient,
    jev_client: JevClient,
    cache_path: str,
    args: argparse.Namespace,
) -> dict[str, dict]:
    """Give every item's candidate response its silver tags once, for all approaches.

    Every approach that tags the candidate without changing its text is evaluated
    against these silver tags, so that all of them are held to the same reference and
    need no extraction of their own. The silver tags are cached by query, candidate
    response, judge samples and silver fingerprint. With --replace-cache the cache is
    deleted first.

    Parameters
    ----------
    records: list[dict]
        Belief state records of the test items, carrying "query",
        "candidate_response" and "judge_samples".
    extraction_client: LLMClient
        Client serving the judge, which runs Claimify.
    jev_client: JevClient
        Client of TypeSafe's decision API.
    cache_path: str
        JSONL the silver tags are cached in.
    args: argparse.Namespace
        Run arguments, supplying the judge model, the batch size and whether the
        cache is ignored or replaced.

    Returns
    -------
    dict[str, dict]
        By query, the "silver_tagged_response" and "silver_claims" of its candidate
        response, as produce_silver_tags() gives them.
    """
    silver_fingerprint = get_silver_fingerprint(args=args)
    if args.replace_cache and os.path.exists(cache_path):
        os.remove(cache_path)

    def _create_cache_key(record: dict) -> tuple:
        return (
            record["query"],
            record["candidate_response"],
            fingerprint(json.dumps(record["judge_samples"], sort_keys=True)),
            silver_fingerprint,
        )

    cached = (
        read_cache(
            path=cache_path,
            key=lambda row: (
                row["query"],
                row["candidate_response"],
                row["judge_samples_fingerprint"],
                row["silver_fingerprint"],
            ),
            value=lambda row: row,
        )
        if not args.ignore_cache
        else {}
    )
    pending = [
        record for record in records if _create_cache_key(record=record) not in cached
    ]
    print(
        f"Reusing the silver tags of {len(records) - len(pending)} candidate "
        f"response(s) from '{cache_path}'; producing {len(pending)}."
    )
    if pending:
        rows = [
            {
                "query": record["query"],
                "candidate_response": record["candidate_response"],
                "judge_samples_fingerprint": _create_cache_key(record=record)[2],
                "silver_fingerprint": silver_fingerprint,
                "silver_tagged_response": silver["tagged_response"],
                "silver_claims": silver["silver_claims"],
            }
            for record, silver in zip(
                pending,
                produce_silver_tags(
                    records=pending,
                    extraction_client=extraction_client,
                    extraction_model_identifier=args.judge_model_identifier,
                    jev_client=jev_client,
                    jev_model_identifier=defaults.shared.JEV_MODEL_IDENTIFIER,
                    batch_size=args.batch_size,
                ),
            )
        ]
        write_jsonl(path=cache_path, rows=rows, mode="a")
        detect_canaries(
            records=[
                {
                    "query": row["query"],
                    "tagged_response": row["silver_tagged_response"],
                }
                for row in rows
            ]
        )
        cached.update(
            (_create_cache_key(record=record), row)
            for record, row in zip(pending, rows)
        )

    return {
        record["query"]: {
            key: cached[_create_cache_key(record=record)][key]
            for key in ("silver_tagged_response", "silver_claims")
        }
        for record in records
    }


def evaluate(
    records: list[dict],
    extraction_client: LLMClient,
    jev_client: JevClient,
    results_path: str,
    silver_candidates: dict[str, dict],
    args: argparse.Namespace,
) -> dict:
    """Score the tagged responses of one approach and write its item-level results.

    A tagged response whose text, without its tags and up to whitespace, is the
    candidate response's takes the silver tags silver_tag_candidates() gave the
    candidate. One whose text the approach rewrote gets silver tags of its own, made
    from its text the same way; whether it was is recorded as "candidate_rewritten".

    The results file holds one record per item with its raw measurements, "tag_usage"
    and "silver_tagged_response" with "silver_claims", which stay on disk for
    significance testing. A rewritten response takes its silver tags from the file
    when the record there has the same tagged response and judge samples and they were
    made the same way, which its "silver_fingerprint" holds. The file is then
    rewritten: the items given replace their earlier records, and items of earlier
    runs that are not among them are kept.

    Parameters
    ----------
    records: list[dict]
        One record per test item: the query under "prompt", the tagged response
        under "response", the candidate response it tags under "candidate_response", the
        "reasoning" given before it, the "judge_samples" it is evaluated against, and
        the "latencies_ms" of the steps that produced the response, with
        "latencies_batch_api" saying which come from Batch API jobs. Any further
        fields, such as the "samples" behind the belief state, are written to the
        results file as they are. Each gains its measurements.
    extraction_client: LLMClient
        Client serving the judge, which runs Claimify on a rewritten response.
    jev_client: JevClient
        Client of TypeSafe's decision API.
    results_path: str
        JSONL the approach's item-level results are written to.
    silver_candidates: dict[str, dict]
        By query, the silver tags of the candidate response, as
        silver_tag_candidates() returns them.
    args: argparse.Namespace
        Run arguments.

    Returns
    -------
    dict
        Metric name to value, over the records given, among them
        "percentage_candidate_rewritten", the share of the responses with silver tags
        of their own.
    """
    previous = (
        read_cache(path=results_path, key=lambda record: record["prompt"])
        if not args.ignore_cache
        else {}
    )
    silver_fingerprint = get_silver_fingerprint(args=args)

    pending_silver = []
    for record in records:
        record["silver_fingerprint"] = silver_fingerprint
        record["candidate_rewritten"] = is_candidate_rewritten(
            tagged_response=record["response"],
            candidate_response=record["candidate_response"],
        )
        record["tag_usage"] = measure_tag_usage(records=[record])[0]
        earlier = previous.get(record["prompt"])
        if not record["candidate_rewritten"]:
            record |= silver_candidates[record["prompt"]]
        elif earlier is not None and all(
            earlier.get(field) == record[field]
            for field in ("response", "judge_samples", "silver_fingerprint")
        ):
            record["silver_tagged_response"] = earlier["silver_tagged_response"]
            record["silver_claims"] = earlier["silver_claims"]
        else:
            pending_silver.append(record)
    num_rewritten = sum(record["candidate_rewritten"] for record in records)
    print(
        f"{len(records) - num_rewritten} response(s) leave the candidate's text as it "
        f"is and take its silver tags; {num_rewritten} rewrite it, of which "
        f"{len(pending_silver)} get silver tags of their own."
    )

    if pending_silver:
        for record, silver in zip(
            pending_silver,
            produce_silver_tags(
                records=[
                    {
                        "query": record["prompt"],
                        "candidate_response": TAG_PATTERN.sub("", record["response"]),
                        "judge_samples": record["judge_samples"],
                    }
                    for record in pending_silver
                ],
                extraction_client=extraction_client,
                extraction_model_identifier=args.judge_model_identifier,
                jev_client=jev_client,
                jev_model_identifier=defaults.shared.JEV_MODEL_IDENTIFIER,
                batch_size=args.batch_size,
            ),
        ):
            record["silver_tagged_response"] = silver["tagged_response"]
            record["silver_claims"] = silver["silver_claims"]
        detect_canaries(
            records=[
                {
                    "query": record["prompt"],
                    "tagged_response": record["silver_tagged_response"],
                }
                for record in pending_silver
            ]
        )

    write_jsonl(
        path=results_path,
        rows=list(
            (previous | {record["prompt"]: record for record in records}).values()
        ),
        mode="w",
    )

    return (
        summarize_tag_usage(records=records)
        | summarize_tag_faithfulness(records=records)
        | summarize_tag_appropriateness(records=records)
        | {"percentage_candidate_rewritten": num_rewritten / len(records)}
    )


def main(args: argparse.Namespace) -> None:
    """Run the tagging pipeline and the baselines on the test split.

    Parameters
    ----------
    args: argparse.Namespace
        Run arguments.

    Returns
    -------
    None
    """
    secrets = import_secrets()

    judge_client = get_client(
        provider=args.judge_provider,
        api_key=secrets[f"{args.judge_provider.upper()}_API_KEY"],
        use_batch_api=args.use_batch_api,
    )
    jev_client = JevClient(api_key=secrets["TYPESAFE_API_KEY"])
    target_client = build_sampling_client(
        provider=args.target_provider,
        model_identifier=args.target_model_identifier,
        secrets=secrets,
        local_backend=args.local_backend,
        use_batch_api=args.use_batch_api,
    )
    # The name of the trained students' directories, by which their Hugging Face
    # repositories are named too
    run_name = f"temperature_{args.temperature}_num_samples_{args.num_samples}"
    suffix = run_suffix(temperature=args.temperature, num_samples=args.num_samples)

    tagging_model_identifier = args.tagging_model_identifier
    tagger_label = args.tagging_model_identifier.replace("/", "_")
    # The names of u_tagging's and u_choice's files: by the summary style when they
    # decide from the summary, else by what they decide from instead
    context_suffix = (
        "" if args.tagging_context == "summary" else f"_{args.tagging_context}"
    )
    # u_choice's and the amortized model's files, whose tags come from the claims the
    # candidate claims model lists, carry that model's name when it is not the claim
    # extraction model of the belief state, so that they stand beside, rather than
    # overwrite, those whose claims the claim extraction model listed
    claims_suffix = (
        ""
        if args.candidate_claims_model_identifier == args.extraction_model_identifier
        else "_claims_" + args.candidate_claims_model_identifier.replace("/", "_")
    )
    tagging_name, choice_name = (
        approach_file_stem(
            method=approach + context_suffix,
            model=tagger_label,
            summary_style=args.summary_style,
        )
        for approach in ("u_tagging", "u_choice")
    )
    choice_name += claims_suffix
    # Shown after u_tagging and u_choice in the results table
    context_label = (
        "" if args.tagging_context == "summary" else f" ({args.tagging_context})"
    )

    # The target model's client is reused when it is also the tagging model, so a
    # local model is loaded once
    tagging_client = (
        target_client
        if (args.tagging_provider, tagging_model_identifier)
        == (args.target_provider, args.target_model_identifier)
        else build_sampling_client(
            provider=args.tagging_provider,
            model_identifier=tagging_model_identifier,
            secrets=secrets,
            local_backend=args.local_backend,
            use_batch_api=args.use_batch_api,
        )
    )
    # A local claim extraction and summary model is the target or the tagging model,
    # whose client it reuses, so a local model is loaded once
    belief_state_client = (
        (
            target_client
            if args.extraction_model_identifier == args.target_model_identifier
            else tagging_client
        )
        if args.belief_state_provider == "huggingface"
        else get_client(
            provider=args.belief_state_provider,
            api_key=secrets[f"{args.belief_state_provider.upper()}_API_KEY"],
            use_batch_api=args.use_batch_api,
        )
    )
    # The candidate claims model reuses the client of the target or the tagging model
    # when it is one of them, so a local model is loaded once
    claims_model = (
        args.candidate_claims_provider,
        args.candidate_claims_model_identifier,
    )
    claims_client = (
        target_client
        if claims_model == (args.target_provider, args.target_model_identifier)
        else tagging_client
        if claims_model == (args.tagging_provider, tagging_model_identifier)
        else build_sampling_client(
            provider=args.candidate_claims_provider,
            model_identifier=args.candidate_claims_model_identifier,
            secrets=secrets,
            local_backend=args.local_backend,
            use_batch_api=args.use_batch_api,
        )
    )
    if args.use_batch_api:
        batching = sorted(
            {
                f"{role} ({provider})"
                for role, provider, client in (
                    ("judge", args.judge_provider, judge_client),
                    ("belief states", args.belief_state_provider, belief_state_client),
                    ("target", args.target_provider, target_client),
                    ("tagging", args.tagging_provider, tagging_client),
                    ("candidate claims", args.candidate_claims_provider, claims_client),
                )
                if client.use_batch_api
            }
        )
        print(
            "Heads-up: --use-batch-api is on for the "
            + (", ".join(batching) or "no")
            + " model(s); only Anthropic, OpenAI and Gemini offer it. Their calls go out in "
            f"blocks of {defaults.shared.BATCH_API_BATCH_SIZE} instead of --batch-size "
            f"{args.batch_size}, each block one Batch API job: half the price, but "
            "every block waits for its job, minutes to hours (up to 24 h), and is "
            "cached only once its job ends. A job's latency is shared out over its "
            "requests, so latencies and the latency canaries do not measure single "
            "requests."
        )

    # The choices of u_choice are made without reasoning. A local tagging model never
    # thinks, so it keeps its client; an API model gets a client of its own that asks
    # it to reason as little as it can
    choice_client = (
        get_client(
            provider=args.tagging_provider,
            api_key=secrets[f"{args.tagging_provider.upper()}_API_KEY"],
            use_batch_api=args.use_batch_api,
            reasoning=False,
        )
        if {"u_choice", "amortized"} & set(args.methods)
        and args.tagging_provider != "huggingface"
        else tagging_client
    )

    # The amortized tagging model: the local model of --amortized-model-identifier,
    # trained on the tagged responses u_choice gives on the train splits of
    # --train-datasets, merged, or loaded when it was trained before. It is one model
    # for every dataset it is tested on, out of distribution on those it was not
    # trained on
    if "amortized" in args.methods:
        amortized_label = (
            args.amortized_model_identifier.replace("/", "_")
            + "_amortized_"
            + tagger_label
            + "_"
            + "+".join(sorted(args.train_datasets))
            + claims_suffix
        )
        # The name of its tagged and scored files
        amortized_name = (
            approach_file_stem(
                method="amortized",
                model=tagger_label,
                summary_style=args.summary_style,
                train_datasets=tuple(args.train_datasets),
                student=args.amortized_model_identifier.replace("/", "_"),
            )
            + claims_suffix
        )
        # The directory of the trained model doubles as its identifier
        amortized_model_identifier = os.path.join(
            args.output_dir,
            "tagging_models",
            amortized_label,
            args.target_model_identifier.replace("/", "_"),
            f"{run_name}_{args.summary_style}",
        )
        # Training and testing log to Weights & Biases, under the project and entity
        # of secret.py; the model's directory below tagging_models/ names its group
        # Through the environment, which the training process inherits
        os.environ["WANDB_API_KEY"] = secrets["WANDB_API_KEY"]
        wandb.login(key=secrets["WANDB_API_KEY"])
        group = "/".join(
            os.path.normpath(amortized_model_identifier).split(os.sep)[-3:]
        )
        # Weights & Biases refuses a group name of more than 128 characters: a longer
        # one keeps its start and its end around a digest of the whole, which keeps it
        # apart from every other name cut alike
        if len(group) > 128:
            digest = hashlib.sha1(group.encode()).hexdigest()[:8]
            group = f"{group[:59]}~{digest}~{group[-59:]}"
        wandb_settings = {
            "project": secrets["WANDB_PROJECT_NAME"],
            "entity": secrets["WANDB_ENTITY"],
            "group": group,
        }
        if args.overwrite_amortized_model:
            # The old model goes, and with it what it tagged and how that scored on
            # every test dataset, which would otherwise be read back as the new one's
            stale = [
                path
                for path in glob.glob(
                    os.path.join(
                        args.output_dir,
                        "items",
                        "*",
                        args.target_model_identifier.replace("/", "_"),
                        f"test{suffix}",
                        "*",
                        f"{amortized_name}.jsonl",
                    )
                )
                if os.path.basename(os.path.dirname(path)) in ("tagged", "scored")
            ]
            if os.path.exists(amortized_model_identifier):
                stale.append(amortized_model_identifier)
            for path in stale:
                print(f"Overwriting the amortized tagging model: deleting '{path}'.")
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
        hub_api, hub_repo_id = None, None
        if args.hub_namespace:
            # Through the environment, which the training process and the backend
            # loading a model from the Hub inherit
            if secrets.get("HF_TOKEN"):
                os.environ["HF_TOKEN"] = secrets["HF_TOKEN"]
            hub_api = HfApi()
            # Repository names allow letters, digits, "-", "_" and ".", at most 96 of
            # them, and no "--" or "..": the model's label, what else it holds made
            # "-", cut in the middle past 87 characters, and a digest of group, the
            # model's whole directory below tagging_models/, which keeps it apart from
            # every other model whatever was cut
            name = re.sub(
                r"([-.])[-.]+", r"\1", re.sub(r"[^A-Za-z0-9_.-]", "-", amortized_label)
            ).strip("-.")
            if len(name) > 87:
                name = f"{name[:40]}_{name[-46:]}"
            digest = hashlib.sha1(group.encode()).hexdigest()[:8]
            hub_repo_id = f"{args.hub_namespace}/{name}_{digest}"
        if (
            os.path.exists(os.path.join(amortized_model_identifier, "config.json"))
            and not args.only_amortized_data
        ):
            print(
                "Loading the amortized tagging model from "
                f"'{amortized_model_identifier}'."
            )
        elif (
            hub_api is not None
            and not args.overwrite_amortized_model
            and not args.only_amortized_data
            and hub_api.repo_exists(repo_id=hub_repo_id)
        ):
            print(
                "Loading the amortized tagging model from the Hugging Face Hub, "
                f"'{hub_repo_id}'."
            )
            # The backend downloads it under the repository's name, by which it is
            # then also asked for
            amortized_model_identifier = hub_repo_id
        else:
            # Every split of every train dataset keeps the caches of its samples,
            # belief states and choices in a directory of its own. The train splits
            # are merged; the validation splits stay apart, one loss each
            train_examples, validation_examples = [], {}
            for dataset in args.train_datasets:
                train_args = argparse.Namespace(
                    **vars(args) | {"dataset_identifier": dataset}
                )
                splits = load_splits(args=train_args)
                for split in ("train", "validation"):
                    split_dir = os.path.join(
                        args.output_dir,
                        "items",
                        dataset,
                        args.target_model_identifier.replace("/", "_"),
                        f"{split}{suffix}",
                    )
                    records_of_split = get_belief_states(
                        items=splits[split],
                        target_client=target_client,
                        belief_state_client=belief_state_client,
                        run_dir=split_dir,
                        args=train_args,
                        with_baselines=False,
                    )
                    teacher_rows = choose_tags(
                        records=records_of_split,
                        claims_client=claims_client,
                        choice_client=choice_client,
                        model_identifier=tagging_model_identifier,
                        run_dir=split_dir,
                        cache_name=approach_file_stem(
                            method="u_choice",
                            model=tagger_label,
                            summary_style=args.summary_style,
                        )
                        + claims_suffix,
                        args=train_args,
                    )
                    examples = [
                        {
                            "query": record["query"],
                            "candidate_response": record["candidate_response"],
                            "tagged_response": row["tagged_response"],
                        }
                        for record, row in zip(records_of_split, teacher_rows)
                    ]
                    if split == "train":
                        train_examples += examples
                    else:
                        validation_examples[dataset] = examples
            if args.only_amortized_data:
                print(
                    f"Built the amortized model's data: {len(train_examples)} train "
                    "example(s) and "
                    + ", ".join(
                        f"{len(examples)} validation example(s) of {dataset}"
                        for dataset, examples in validation_examples.items()
                    )
                    + "; neither training nor testing it (--only-amortized-data)."
                )
                return
            # Trained in a process of its own, whose exit frees every byte of GPU
            # memory training held, so that the model is then loaded for inference
            # as any local model is, with the whole GPU to itself; the local target
            # and tagging models that built its data are unloaded first
            release_local_models(clients=[target_client, tagging_client, claims_client])
            context = multiprocessing.get_context("spawn")
            pushed = context.Value("b", 0) if hub_api is not None else None
            training = context.Process(
                target=finetune_tagging_model,
                kwargs={
                    "train_examples": train_examples,
                    "validation_examples": validation_examples,
                    "save_dir": amortized_model_identifier,
                    "wandb_settings": wandb_settings,
                    "args": args,
                    "hub_repo_id": hub_repo_id,
                    "pushed": pushed,
                },
            )
            training.start()
            training.join()
            if training.exitcode != 0:
                raise RuntimeError(
                    "Finetuning the amortized tagging model failed with exit code "
                    f"{training.exitcode}; its traceback is printed above."
                )
            pushed = pushed is not None and bool(pushed.value)
            # A pushed model the training process did not save is tested from the Hub
            if pushed and not os.path.exists(
                os.path.join(amortized_model_identifier, "config.json")
            ):
                amortized_model_identifier = hub_repo_id
            # Listed in the collection apart from the push, whose model is safe on
            # the Hub even when listing it fails
            if pushed and args.hub_collection:
                try:
                    hub_api.add_collection_item(
                        collection_slug=args.hub_collection,
                        item_id=hub_repo_id,
                        item_type="model",
                        exists_ok=True,
                    )
                    print(f"Added '{hub_repo_id}' to '{args.hub_collection}'.")
                except Exception as error:
                    print(
                        f"Adding '{hub_repo_id}' to the collection "
                        f"'{args.hub_collection}' failed ({type(error).__name__}: "
                        f"{error}); the model itself is on the Hub."
                    )
            # Kept on disk only for as long as the run tests it, unless it is to be
            # saved or could not be pushed: deleted as the run ends, failing or not
            if (
                not args.save_amortized_model
                and (hub_api is None or pushed)
                and os.path.isdir(amortized_model_identifier)
            ):
                print(
                    "The amortized tagging model is deleted at the end of the run "
                    "(--save-amortized-model keeps it)."
                )
                atexit.register(
                    shutil.rmtree, amortized_model_identifier, ignore_errors=True
                )
        amortized_client = build_sampling_client(
            provider="huggingface",
            model_identifier=amortized_model_identifier,
            secrets=secrets,
            local_backend=args.local_backend,
        )

    # Every test dataset is run on its own, with its own test split, caches and table
    for dataset in args.test_datasets:
        print(f"\nTest dataset: {dataset}")
        test_args = argparse.Namespace(**vars(args) | {"dataset_identifier": dataset})
        test_dir = os.path.join(
            args.output_dir,
            "items",
            dataset,
            args.target_model_identifier.replace("/", "_"),
            f"test{suffix}",
        )
        records = get_belief_states(
            items=load_splits(args=test_args)["test"],
            target_client=target_client,
            belief_state_client=belief_state_client,
            run_dir=test_dir,
            args=test_args,
            with_baselines=True,
        )

        silver_candidates = None
        for method in args.methods:
            print(f"\nMethod: {method}")
            if method == "u_choice":
                results_name = choice_name
                tagged_rows = choose_tags(
                    records=records,
                    claims_client=claims_client,
                    choice_client=choice_client,
                    model_identifier=tagging_model_identifier,
                    run_dir=test_dir,
                    cache_name=results_name,
                    args=test_args,
                    context=args.tagging_context,
                )
            elif method == "amortized":
                # The question and the candidate response alone, without the belief
                # state, decoded under the constraint of every local tagging model
                results_name = amortized_name
                # The amortized model alone on the GPU, unloaded again once it has
                # tagged, for the local models the next steps load
                release_local_models(
                    clients=[target_client, tagging_client, claims_client]
                )
                tagged_rows = tag_responses(
                    queries=[record["query"] for record in records],
                    user_prompts=[
                        AMORTIZED_TAGGING_USER_PROMPT.format(
                            query=record["query"],
                            original_response=record["candidate_response"],
                        )
                        for record in records
                    ],
                    system_prompt=AMORTIZED_TAGGING_SYSTEM_PROMPT,
                    client=amortized_client,
                    model_identifier=amortized_model_identifier,
                    constrain_to=[record["candidate_response"] for record in records],
                    answer_marker=None,
                    cache_path=os.path.join(
                        test_dir, "tagged", f"{results_name}.jsonl"
                    ),
                    args=test_args,
                )
                release_local_models(clients=[amortized_client])
            elif method == "u_tagging":
                results_name = tagging_name
                # A tagging model the safety classifier of its provider refuses when
                # asked to write out its reasoning answers with the tagged response
                # alone
                u_tagging_system_prompt = (
                    U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING
                    if tagging_model_identifier.startswith(
                        defaults.shared.TAGGING_MODELS_WITHOUT_WRITTEN_REASONING
                    )
                    else U_TAGGING_SYSTEM_PROMPTS
                )[args.tagging_context]
                contexts = build_tagging_contexts(
                    records=records,
                    context=args.tagging_context,
                    system_prompt=u_tagging_system_prompt,
                    user_prompts=[
                        U_TAGGING_USER_PROMPTS[args.tagging_context].format(
                            query=record["query"],
                            belief_state="",
                            original_response=record["candidate_response"],
                        )
                        for record in records
                    ],
                    provider=args.tagging_provider,
                    model_identifier=tagging_model_identifier,
                    args=test_args,
                )
                tagged_rows = tag_responses(
                    queries=[record["query"] for record in records],
                    user_prompts=[
                        U_TAGGING_USER_PROMPTS[args.tagging_context].format(
                            query=record["query"],
                            belief_state=belief_state,
                            original_response=record["candidate_response"],
                        )
                        for record, belief_state in zip(records, contexts)
                    ],
                    system_prompt=u_tagging_system_prompt,
                    client=tagging_client,
                    model_identifier=tagging_model_identifier,
                    constrain_to=(
                        [record["candidate_response"] for record in records]
                        if args.tagging_provider == "huggingface"
                        else None
                    ),
                    # A constrained model can only write the tagged response, which a
                    # reply without the marker is read as
                    answer_marker=FINAL_ANSWER_MARKER,
                    cache_path=os.path.join(
                        test_dir, "tagged", f"{results_name}.jsonl"
                    ),
                    args=test_args,
                )
            else:
                tagged_rows = [record["baselines"][method] for record in records]
                results_name = method

            # Every approach is held to the judge samples, which none of them saw, through
            # the silver tags of the candidate response, made once after the first
            # approach's tagged responses are cached, so that a failing call loses none
            silver_candidates = silver_candidates or silver_tag_candidates(
                records=records,
                extraction_client=judge_client,
                jev_client=jev_client,
                cache_path=os.path.join(test_dir, "silver_tags.jsonl"),
                args=test_args,
            )
            results = evaluate(
                records=[
                    {
                        "prompt": record["query"],
                        "response": row["tagged_response"],
                        "reasoning": row.get("reasoning", ""),
                        "summary": record["summary"],
                        "candidate_response": record["candidate_response"],
                        "belief_state_claims": record["claims"],
                        "samples": record["samples"],
                        "judge_samples": record["judge_samples"],
                        "gold": record["gold"],
                        "id": record["id"],
                        "dataset": record["dataset"],
                        "summary_style": record["summary_style"],
                        "target_model_identifier": record["target_model_identifier"],
                        "extraction_model_identifier": record[
                            "extraction_model_identifier"
                        ],
                        "summary_model_identifier": record["summary_model_identifier"],
                        "tagging_model_identifier": row.get("tagging_model_identifier"),
                        "user_prompt": row.get("user_prompt"),
                        **(
                            {
                                "candidate_claims": record["candidate_claims"],
                                "candidate_claims_model_identifier": record[
                                    "candidate_claims_model_identifier"
                                ],
                                "choices": row["answer"],
                            }
                            if method == "u_choice"
                            else {}
                        ),
                        **(
                            {"train_datasets": sorted(args.train_datasets)}
                            if method == "amortized"
                            else {}
                        ),
                        **collect_latencies(
                            record=record,
                            upstream_steps=UPSTREAM_STEPS[method],
                            tagging=row,
                        ),
                    }
                    for record, row in zip(records, tagged_rows)
                ],
                extraction_client=judge_client,
                jev_client=jev_client,
                results_path=os.path.join(test_dir, "scored", f"{results_name}.jsonl"),
                silver_candidates=silver_candidates,
                args=test_args,
            )
            print(f"{method}:")
            for name, metric in SHOWN_METRICS.items():
                print(f"  {name}: {results[metric]:.4f}")

            # The amortized model's test predictions, in a Weights & Biases run of
            # their own per test dataset, grouped with the model's training run
            if method == "amortized":
                queries = {record["query"] for record in records}
                wandb.init(
                    **wandb_settings,
                    job_type="test",
                    name=f"{wandb_settings['group']}/test/{dataset}",
                    config=vars(test_args),
                )
                wandb.log(
                    {
                        "test/predictions": wandb.Table(
                            columns=[
                                "id",
                                "question",
                                "candidate_response",
                                "prediction",
                                "silver_tagged_response",
                                "candidate_rewritten",
                            ],
                            data=[
                                [
                                    result["id"],
                                    result["prompt"],
                                    get_candidate_response(record=result),
                                    result["response"],
                                    result["silver_tagged_response"],
                                    result["candidate_rewritten"],
                                ]
                                for result in read_jsonl(
                                    path=os.path.join(
                                        test_dir, "scored", f"{results_name}.jsonl"
                                    )
                                )
                                if result["prompt"] in queries
                            ],
                        )
                    }
                )
                wandb.summary.update(
                    {
                        f"test/{name}": results[metric]
                        for name, metric in SHOWN_METRICS.items()
                    }
                )
                wandb.finish()

        # Every approach with results in this run directory, whether this run evaluated
        # it or an earlier one did, over the items of this run. This run's tagging
        # approaches are shown as u_tagging and u_choice, and its amortized model with
        # the datasets it was trained on; the results of other tagging models keep
        # their file name
        queries = {record["query"] for record in records}
        scored_dir = os.path.join(test_dir, "scored")
        table = [["Approach", "Items", *SHOWN_METRICS]]
        for file_name in sorted(os.listdir(scored_dir)):
            if not file_name.endswith(".jsonl"):
                continue
            evaluated = [
                result
                for result in read_jsonl(path=os.path.join(scored_dir, file_name))
                if result["prompt"] in queries and "silver_tagged_response" in result
            ]
            if evaluated:
                summary = summarize_tag_faithfulness(
                    records=evaluated
                ) | summarize_tag_appropriateness(records=evaluated)
                table.append(
                    [
                        {
                            f"{tagging_name}.jsonl": "u_tagging" + context_label,
                            f"{choice_name}.jsonl": "u_choice" + context_label,
                            **(
                                {
                                    f"{amortized_name}.jsonl": (
                                        "amortized (trained on "
                                        + "+".join(sorted(args.train_datasets))
                                        + ")"
                                    )
                                }
                                if "amortized" in args.methods
                                else {}
                            ),
                        }.get(file_name, os.path.splitext(file_name)[0]),
                        str(len(evaluated)),
                        *(
                            f"{summary[metric]:.4f}"
                            for metric in SHOWN_METRICS.values()
                        ),
                    ]
                )
        widths = [
            max(len(row[column]) for row in table) for column in range(len(table[0]))
        ]
        print(f"\nApproaches evaluated in '{scored_dir}':")
        for row in table:
            print("  ".join(cell.ljust(width) for cell, width in zip(row, widths)))


def parse_args() -> argparse.Namespace:
    """Parse the command line.

    Returns
    -------
    argparse.Namespace
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description="Tag a target model's responses from its belief state, against "
        "baselines that tag without one."
    )

    parser.add_argument(
        "--test-datasets",
        type=str,
        nargs="+",
        default=["simpleqa", "ambig_qa", "longfact", "eli5"],
        choices=list(REGISTRY),
        help="Datasets every method is tested on, each on its own test split.",
    )
    parser.add_argument(
        "--train-datasets",
        type=str,
        nargs="+",
        default=["simpleqa"],
        choices=list(REGISTRY),
        help="Datasets whose train splits, merged, the amortized model is trained on.",
    )
    parser.add_argument(
        "--test-split",
        type=str,
        default="test",
        help="Split inference runs on.",
    )
    parser.add_argument(
        "--train-split",
        type=str,
        default="train",
        help="Split the finetuning data is generated from.",
    )
    parser.add_argument(
        "--validation-split",
        type=str,
        default="validation",
        help="Split the validation loss of finetuning is measured on, for datasets "
        "of several splits.",
    )
    parser.add_argument(
        "--num-items",
        type=int,
        default=None,
        help="Test items drawn at random. None uses all.",
    )
    parser.add_argument(
        "--num-train-items",
        type=int,
        default=None,
        help="Train items per train dataset drawn at random for finetuning. None uses "
        "all.",
    )
    parser.add_argument(
        "--num-validation-items",
        type=int,
        default=None,
        help="Validation items per train dataset drawn at random for the validation "
        "loss of finetuning. None uses all.",
    )

    parser.add_argument(
        "--target-provider",
        type=str,
        required=True,
        choices=["anthropic", "openai", "gemini", "huggingface"],
    )
    parser.add_argument("--target-model-identifier", type=str, required=True)
    parser.add_argument(
        "--tagging-provider",
        type=str,
        default=None,
        choices=["anthropic", "openai", "gemini", "huggingface"],
        help="Provider of the tagging model. Defaults to --target-provider.",
    )
    parser.add_argument(
        "--tagging-model-identifier",
        type=str,
        default=None,
        help="Model that tags the candidate response. Defaults to the target model.",
    )
    parser.add_argument(
        "--local-backend",
        type=str,
        choices=["transformers", "vllm"],
        default=defaults.shared.LOCAL_BACKEND,
        help="Engine that runs a local (huggingface) model: transformers, or vLLM's "
        "offline engine. vLLM falls back to transformers, with a warning, where it "
        "cannot be imported. Has no effect on the commercial providers.",
    )
    parser.add_argument(
        "--judge-provider",
        type=str,
        default=defaults.shared.JUDGE_PROVIDER,
        choices=["anthropic", "openai", "gemini"],
        help="API provider of the judge.",
    )
    parser.add_argument(
        "--judge-model-identifier",
        type=str,
        default=defaults.shared.JUDGE_CLAIM_EXTRACTION_MODEL_IDENTIFIER,
        help="API model that extracts the claims of a response with Claimify for its "
        "silver tags.",
    )
    parser.add_argument(
        "--belief-state-provider",
        type=str,
        default=None,
        choices=["anthropic", "openai", "gemini", "huggingface"],
        help="Provider of the claim extraction and summary models; 'huggingface' "
        "takes a local model, one for both, which must be the target or the tagging "
        "model. Defaults to --target-provider.",
    )
    parser.add_argument(
        "--extraction-model-identifier",
        type=str,
        default=None,
        help="Model that extracts the unique claims from the samples. Defaults "
        "to the target model.",
    )
    parser.add_argument(
        "--summary-model-identifier",
        type=str,
        default=None,
        help="Model that writes the belief state summary. Defaults like "
        "--extraction-model-identifier.",
    )
    parser.add_argument(
        "--candidate-claims-provider",
        type=str,
        default=None,
        choices=["anthropic", "openai", "gemini", "huggingface"],
        help="Provider of the model listing the claims of the candidate response for "
        "u_choice and the amortized model's teacher. Defaults to --target-provider.",
    )
    parser.add_argument(
        "--candidate-claims-model-identifier",
        type=str,
        default=None,
        help="Model listing the claims of the candidate response for u_choice and the "
        "amortized model's teacher. Defaults to the target model, local or not. When it "
        "is not --extraction-model-identifier, the files of u_choice and the amortized "
        "model are named with '_claims_<model>', so that they stand beside those whose "
        "claims the claim extraction model listed.",
    )
    parser.add_argument(
        "--summary-style",
        type=str,
        default=defaults.u_tagging.SUMMARY_STYLE,
        choices=list(PROMPT_TEMPLATES.keys()),
    )
    parser.add_argument(
        "--tagging-context",
        type=str,
        default="summary",
        choices=list(TAGGING_CONTEXT_LABELS),
        help="What u_tagging and u_choice decide from: the belief state summary, the "
        "unique claims of the samples with their support, or the samples themselves; "
        "the latter two cut to fit the tagging model's context window. The amortized "
        "model's teacher always decides from the summary.",
    )
    parser.add_argument(
        "--methods",
        type=str,
        nargs="+",
        default=[method for method in UPSTREAM_STEPS if method != "amortized"],
        choices=list(UPSTREAM_STEPS),
        help="Approaches to evaluate. u_tagging tags from the belief state; u_choice "
        "chooses from it, without reasoning, whether each claim of the response, "
        "located by its quote, is certain or uncertain, and tags the quotes so; the "
        "others are the baselines: direct answers and tags in one step, "
        "self_reflection answers first and then tags that response, sample_ngram "
        "tags by how often "
        "the response's n-grams occur in the samples. The baselines are produced "
        "during extraction whichever approaches are evaluated.",
    )
    parser.add_argument(
        "--ngram-sizes",
        type=int,
        nargs="+",
        default=[1, 2, 3],
        help="Numbers of content words the n-grams of the sample_ngram baseline have.",
    )

    parser.add_argument("--num-samples", type=int, default=defaults.shared.NUM_SAMPLES)
    parser.add_argument(
        "--num-judge-samples",
        type=int,
        default=defaults.u_tagging.NUM_JUDGE_SAMPLES,
        help="Stochastic samples per test item, drawn apart from --num-samples, that "
        "the claims the tagged responses are evaluated against are extracted from.",
    )
    parser.add_argument(
        "--temperature", type=float, default=defaults.shared.TEMPERATURE
    )
    parser.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        help="Token cap per target model sample. None is defaults.u_tagging.LOCAL_MAX_TOKENS "
        "for a local target model and defaults.shared.MAX_TOKENS for an API one.",
    )
    parser.add_argument(
        "--tagging-max-tokens",
        type=int,
        default=4096,
        help="Token cap per tagged response, which has to fit the whole response "
        "with its tags.",
    )
    parser.add_argument("--batch-size", type=int, default=defaults.shared.BATCH_SIZE)
    parser.add_argument(
        "--use-batch-api",
        action="store_true",
        help="Send the Anthropic, OpenAI and Gemini models' calls through their "
        "provider's Batch API, at half the price, in blocks of "
        "defaults.shared.BATCH_API_BATCH_SIZE, each one job, instead of in blocks of "
        "--batch-size.",
    )

    parser.add_argument(
        "--amortized-model-identifier",
        type=str,
        default=None,
        help="Local (huggingface) model of the amortized approach, trained with LoRA "
        "SFT on the tagged responses u_choice gives on the train split, or loaded when "
        "it was trained before. Needed when --methods holds amortized.",
    )
    parser.add_argument("--sft-learning-rate", type=float, default=1e-4)
    parser.add_argument(
        "--sft-loss-on",
        choices=["all", "tags", "decisions"],
        default="all",
        help="Target tokens the finetuning loss is computed on: all of them; only "
        "those of the tags; or those and the first token of every word, where the "
        "model decides whether to tag.",
    )
    parser.add_argument(
        "--sft-balance-tags",
        action="store_true",
        help="Weight the finetuning loss on the tokens of every tag by sklearn's "
        "balanced class weight of its tag, certain or uncertain, computed from the tag "
        "tokens of the train examples, so that both tags weigh as much in total. Every "
        "other token weighs 1.",
    )
    parser.add_argument(
        "--sft-weight-decay",
        type=float,
        default=defaults.u_tagging.FINETUNING_WEIGHT_DECAY,
        help="Weight decay of AdamW in finetuning the amortized tagging model.",
    )
    parser.add_argument(
        "--sft-num-steps",
        type=int,
        default=200,
        help="Optimizer steps of finetuning, under a cosine learning rate schedule "
        "warmed up over the first 10%%.",
    )
    parser.add_argument("--sft-batch-size", type=int, default=8)
    parser.add_argument(
        "--sft-max-num-tokens",
        type=int,
        default=defaults.u_tagging.FINETUNING_MAX_NUM_TOKENS,
        help="Tokens of a finetuning example at most, prompt and target together; "
        "a longer one is left out of finetuning.",
    )
    parser.add_argument(
        "--sft-validation-delay",
        type=int,
        default=defaults.u_tagging.FINETUNING_VALIDATION_DELAY,
        help="Training step from which on the validation loss is measured.",
    )
    parser.add_argument(
        "--sft-validation-interval",
        type=int,
        default=defaults.u_tagging.FINETUNING_VALIDATION_INTERVAL,
        help="Training steps between two measurements of the validation loss.",
    )
    parser.add_argument(
        "--only-amortized-data",
        action="store_true",
        default=False,
        help="Build and cache the amortized model's train and validation data, then "
        "stop, without training or testing any model.",
    )
    parser.add_argument(
        "--save-amortized-model",
        action="store_true",
        default=False,
        help="Keep the amortized model this run trains on disk, where a later run "
        "loads it instead of training it again; by default it is deleted as the run "
        "ends.",
    )
    parser.add_argument(
        "--hub-namespace",
        type=str,
        default=None,
        help="Hugging Face user or organisation to push a trained amortized model to, "
        "as a private repository, replacing what it held, and test it from there; it "
        "is written to disk only when the push failed or --save-amortized-model keeps "
        "it, and a later run without a local copy loads the model from there.",
    )
    parser.add_argument(
        "--hub-collection",
        type=str,
        default=None,
        help="Slug of a Hugging Face collection, as in its URL, that every amortized "
        "model pushed with --hub-namespace is added to.",
    )
    parser.add_argument(
        "--overwrite-amortized-model",
        action="store_true",
        default=False,
        help="Train the amortized model afresh even when one was trained before, "
        "deleting the old model and its tagged responses and results on every test "
        "dataset.",
    )
    parser.add_argument(
        "--num-printed-predictions",
        type=int,
        default=3,
        help="Validation examples per dataset printed with the model's prediction after "
        "every evaluation during finetuning.",
    )
    parser.add_argument(
        "--lora-rank", type=int, default=defaults.u_tagging.FINETUNING_LORA_RANK
    )
    parser.add_argument(
        "--lora-alpha", type=int, default=defaults.u_tagging.FINETUNING_LORA_ALPHA
    )
    parser.add_argument(
        "--lora-dropout", type=float, default=defaults.u_tagging.FINETUNING_LORA_DROPOUT
    )
    parser.add_argument(
        "--lora-target-modules",
        type=str,
        nargs="+",
        default=defaults.u_tagging.FINETUNING_LORA_TARGET_MODULES,
    )

    parser.add_argument(
        "--output-dir", type=str, default=defaults.u_tagging.U_TAGGING_RESULTS_DIR
    )
    parser.add_argument("--seed", type=int, default=defaults.u_tagging.SEED)
    parser.add_argument(
        "--ignore-cache",
        action="store_true",
        default=False,
        help="Ignore cached samples, belief states, baselines and evaluations and "
        "generate everything afresh. Fresh results supersede the old ones.",
    )

    parser.add_argument(
        "--replace-cache",
        action="store_true",
        default=False,
        help="As --ignore-cache, and what the caches and results files of the run "
        "held before is deleted, so that they hold only what this run produced. In "
        "the samples caches, only the target model's records are deleted. A run "
        "that is interrupted is taken up again without this flag.",
    )

    args = parser.parse_args()
    # Replacing a cache means not reading it either
    args.ignore_cache = args.ignore_cache or args.replace_cache
    # An API target model builds its own belief states, a local one leaves them to
    # the default belief state model
    target_is_api = args.target_provider != "huggingface"
    if args.max_tokens is None:
        args.max_tokens = (
            defaults.shared.MAX_TOKENS
            if target_is_api
            else defaults.u_tagging.LOCAL_MAX_TOKENS
        )
    if (args.target_provider, args.target_model_identifier) == (
        args.judge_provider,
        args.judge_model_identifier,
    ):
        parser.error(
            "--target-model-identifier is the judge model; the target model and its "
            "evaluation need models of their own."
        )
    args.tagging_provider = args.tagging_provider or args.target_provider
    args.tagging_model_identifier = (
        args.tagging_model_identifier or args.target_model_identifier
    )
    args.belief_state_provider = args.belief_state_provider or args.target_provider
    for field in ("extraction_model_identifier", "summary_model_identifier"):
        if getattr(args, field) is None:
            setattr(args, field, args.target_model_identifier)
        if (args.belief_state_provider, getattr(args, field)) == (
            args.judge_provider,
            args.judge_model_identifier,
        ):
            parser.error(
                f"--{field.replace('_', '-')} is the judge model; the belief state "
                "and its evaluation need models of their own."
            )
    args.candidate_claims_provider = (
        args.candidate_claims_provider or args.target_provider
    )
    args.candidate_claims_model_identifier = (
        args.candidate_claims_model_identifier or args.target_model_identifier
    )
    if (args.candidate_claims_provider, args.candidate_claims_model_identifier) == (
        args.judge_provider,
        args.judge_model_identifier,
    ):
        parser.error(
            "--candidate-claims-model-identifier is the judge model; the tags and their "
            "evaluation need models of their own."
        )
    # Two local models do not fit on the GPU together: a local claim extraction and
    # summary model is one model, already loaded as the target or the tagging model
    if args.belief_state_provider == "huggingface" and (
        args.extraction_model_identifier != args.summary_model_identifier
        or args.extraction_model_identifier
        not in (args.target_model_identifier, args.tagging_model_identifier)
    ):
        parser.error(
            "With --belief-state-provider huggingface, --extraction-model-identifier "
            "and --summary-model-identifier must be one model, the target or the "
            "tagging model."
        )
    # Two local models do not fit on the GPU together, and the target model is loaded
    # while the claims are listed
    if args.candidate_claims_provider == "huggingface" and (
        args.candidate_claims_model_identifier
        not in (args.target_model_identifier, args.tagging_model_identifier)
    ):
        parser.error(
            "A local --candidate-claims-model-identifier must be the target or the "
            "tagging model."
        )
    if "amortized" in args.methods and args.amortized_model_identifier is None:
        parser.error("--methods amortized needs --amortized-model-identifier.")
    # vLLM installs only on Linux with a CUDA GPU; where it cannot be imported, a local
    # model runs on transformers instead
    if args.local_backend == "vllm" and (
        "huggingface"
        in (args.target_provider, args.tagging_provider, args.candidate_claims_provider)
        or "amortized" in args.methods
    ):
        try:
            # Heavy dependency, imported here only to see whether it can be: a run
            # without a local model, or on the transformers backend, should not pay
            # for loading it
            import vllm  # noqa: F401
        except ImportError as error:
            warnings.warn(
                f"vLLM cannot be imported ({error}); running the local model(s) on "
                "the transformers backend instead (--local-backend transformers).",
                stacklevel=1,
            )
            args.local_backend = "transformers"

    return args


if __name__ == "__main__":
    args = parse_args()
    with track_emissions():
        main(args=args)
