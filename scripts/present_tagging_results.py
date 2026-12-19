"""
Present the results of run_tagging_experiments.py.

Prints a LaTeX table to paste into a draft: per dataset of DATASETS, in that order, the
word-level F1 of the tags and the graded appropriateness, and per target model
one line per approach of METHODS, the models in blocks by their group of MODEL_GROUPS,
each block labelled by \grouplabel{<group>}, a macro the draft defines. The table needs
the amsmath, booktabs, multirow and makecell packages. Numbers are shown without the zero before the decimal point, each
followed in a smaller font by its standard deviation over bootstrap draws of the items.
The stars of a significance test, below, are set right after the number, over the start
of its standard deviation.
Of every target model, the best number of every column, as shown, is set in bold.

Within a column, the best line of a target model is compared to every other line of
the same model with a paired bootstrap test. On every draw, the difference between the two lines is shifted by their
difference on the items, which centres it on the null hypothesis of no difference;
the two-sided p-value is (1 + the number of draws on which it lies at least as far
from 0 as the observed difference) / (1 + the number of draws). The p-values of a
model's column are corrected with Holm's method. The best line carries the stars of
SIGNIFICANCE_LEVELS when it is significantly better than every other line of its
model's column, at the largest of its corrected p-values: * for p < 0.05, ** for p < 0.01,
*** for p < 0.001. With B draws no p-value is below 1 / (1 + B), so *** needs more
than 1000 draws.

The results of a model on a dataset are read from
<output-dir>/items/<dataset>/<model>/test<suffix>/scored/,
the directory run_tagging_experiments.py writes them to. U-tagging is read from the
results of the model tagging its own responses, <model>_<summary style>.jsonl, and
u_choice from <model>_<summary style>_choice.jsonl. On a
dataset, every line is scored on the items that all approaches of all models have
results for, and every draw holds the same items for every line, so that any two
lines of a column are compared on the same items. A model without results for every
approach on a dataset is left out of it, its cells shown as "--", as is one whose
results files hold no item with silver tags; which model is left out for that is
reported on stderr.
Of those items, one whose tagged response rewrites the text of the candidate response
on any line, of any approach and model, is dropped from every line: its silver tags
are those of another text than the other lines are held to. The number dropped is
reported per dataset at the end, on stderr, absolute and as a share of the items, and
every rewriting response is written, with its dataset, model, approach, item and the
candidate response it rewrote, to
<output-dir>/main_results/rewritten_items<suffix>.jsonl. A second table follows the
first, the same but on every item, those rewritten included, its scores cached apart.
A table of the amortized
students follows, the one trained on each dataset alone against the one trained on all
of them at once, scored per dataset on the items the first table kept, so that the
student trained on the dataset alone scores as it does there. After it, a table of the tagging context ablation follows, laid out the same:
per target model, free-form and choice u-tagging deciding from the samples, from the
unique claims of the samples with their support, and from the belief state summary
(CONTEXT_METHODS), read from <model>_context_samples[_choice].jsonl,
<model>_context_claims[_choice].jsonl and the u-tagging results above; its bold and
stars compare the six lines of a model. Each table is also written to
<output-dir>/main_results/tables/<table><suffix>.tex, <table> one of main,
main_every_item, amortization and context_ablation.

The scores of a dataset, bootstrap draws included, are cached per table in
<output-dir>/main_results/bootstrap_cache/<dataset>/<table><suffix>.pkl, with a fingerprint
of the contents of the results files they were computed from and of the models,
draws and seed. A dataset whose results are unchanged is read from its cache; one
with new or changed results is scored again, and its cache replaced. Which of the two
happened is reported per dataset on stderr, so that stdout holds only the tables,
each headed by a LaTeX comment describing it.

Next to the tables, a page-wide overview of how the responses are tagged is saved, to
<output-dir>/main_results/figures/tag_usage<suffix>.pdf: one panel per metric of USAGE_METRICS,
in each a group of columns per dataset, one column per approach in its colour and,
after a gap, a last one in grey for the silver tags, holding a small circle per target
model, a diamond in the silver column, which a faint dashed line parts from the
approaches, all on the column's centre and joined by a thin line in the column's colour
from the lowest to the highest.

So is every metric against the cost of every line, F1 to
<output-dir>/main_results/figures/cost_vs_f1<suffix>.pdf and A_gr to
<output-dir>/main_results/figures/cost_vs_appropriateness<suffix>.pdf: a panel per cost, the
latency and the number of tokens per item, both averaged over the items and as
multiples of those of the direct line of the same model and dataset, the lines of
every approach as circles in the colours of the tag usage overview, with a
least-squares line of the metric against the log cost per approach.
A line costs the steps of METHOD_STEPS. Its latencies are those
estimate_tagging_latencies.py estimated for every step as single requests, the samples
sent at once, under "latencies_ms_est", for a result it estimated them for, and the
measured ones otherwise. Its tokens are the output tokens of the steps as the usage of
their calls counted them, the provider's for an API model, hidden reasoning included,
and the local tokenizer's for a local one, in "num_output_tokens" of the results. A
step of an item whose calls were not all counted is counted instead from the texts it generated by the local model's own
tokenizer, which leaves out the raw reply of the claim extraction, of which the claims
stand in for it; for an API model, whose tokenizer is not at hand, the item's tokens
are NaN. How many items of a line had a step counted either way is reported on stderr.

Per dataset and target model, --num-examples items drawn at random from those kept, the
same for every approach, are written to
<output-dir>/main_results/examples/<dataset>_<model><suffix>.md: per item, the
question, its gold answer and the tagged response of the silver tags and of every
approach, in plain text to compare them, and next to them a LaTeX table to paste into
a draft, the certain spans set by \\certain{...} and the uncertain ones by
\\uncertain{...}, macros the head of the file defines in colour.

<suffix> is empty for a run with the default temperature, number of samples and
summary style; otherwise it is the run's suffix (src.tagging.results.run_suffix()),
followed by "_<summary style>" when that is not defaults.u_tagging.SUMMARY_STYLE.

Example usage:
    python -m scripts.present_tagging_results --models gpt-5.4-mini claude-haiku-5-5
"""

# STD
import argparse
import math
import os
import pickle
import re
import sys

# EXT
import matplotlib

# Chosen before pyplot is imported: the script only ever writes files, and a remote box
# has no display for the interactive backends to find
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import ticker
from matplotlib.colors import to_rgba
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.text import Text
from tqdm import tqdm

# PROJECT
import src.defaults as defaults
from src.tagging.tags import (
    TAGS,
    clean_tagged_response,
)
from src.tagging.evaluation import (
    bootstrap_tag_faithfulness,
    get_candidate_response,
    is_candidate_rewritten,
    label_words,
    measure_tag_usage,
    summarize_tag_appropriateness,
    summarize_tag_faithfulness,
    summarize_tag_usage,
)
from src.jsonl import fingerprint, read_jsonl, write_jsonl
from src.tagging.results import (
    AMORTIZED_STUDENT,
    DATASETS,
    METHODS,
    TABLE_MODEL_NAMES,
    approach_file_stem,
    count_tokens,
    provider_of,
    run_suffix,
    step_model,
)

# Approaches a model may lack results for and still be shown
OPTIONAL_METHODS = {"amortized"}
# The amortized student trained on every dataset at once is left out of the plots and
# the main table, and compared only with the student trained on each dataset alone, in a
# table of its own, as "amortized" and "amortized_joint"
AMORTIZATION_METHODS = {
    "amortized": METHODS["amortized"],
    "amortized_joint": "Belief State (amortization; joint)",
}
# The lines of the tagging context ablation, in its table's order, by their results file
# as score_dataset() names them and by the approach and context each line shows:
# free-form and choice u-tagging, each deciding from the samples, from the unique claims
# of the samples with their support, or from the belief state summary, the context of
# the main table. Shown in a table of their own, by run_tagging_experiments.py's
# --tagging-context
CONTEXT_METHODS = {
    "u_tagging_samples": ("Free-form", "Samples"),
    "u_tagging_claims": ("Free-form", "Claims"),
    "u_tagging": ("Free-form", "Summary"),
    "u_choice_samples": ("Choice", "Samples"),
    "u_choice_claims": ("Choice", "Claims"),
    "u_choice": ("Choice", "Summary"),
}
# Metrics shown per dataset, by their key in summarize_tag_faithfulness() or
# summarize_tag_appropriateness() and by the name of their column
METRICS = {
    "word_f1_tags": r"$F_1\uparrow$",
    "appropriateness_graded_tags": r"$A_\text{gr}\uparrow$",
}
# Metrics of the tag usage overview, by their key in summarize_tag_usage(), by the
# label of their axis, the factor they are shown multiplied with and the scale of their
# axis. The counts of tags span orders of magnitude, so the few tags of short answers
# would otherwise sit too close together to tell apart
USAGE_METRICS = {
    "avg_tags_per_response": ("Tags per response", 1, "log"),
    "avg_word_coverage": ("Words tagged (%)", 100, "linear"),
    "percentage_certain_tags": ("Certain tags (%)", 100, "linear"),
}
# Colours of the approaches in the tag usage overview: the Okabe-Ito palette, which stays
# distinguishable under every common form of colour blindness, and for the amortized
# model the indigo of Paul Tol's palette, dark enough to show on white
METHOD_COLORS = {
    "direct": "#0072B2",
    "self_reflection": "#E69F00",
    "sample_ngram": "#009E73",
    "u_tagging": "#CC79A7",
    "u_choice": "#D55E00",
    "amortized": "#332288",
}
# Colour of the silver tags in the tag usage overview, a neutral grey apart from those
# of the approaches
SILVER_COLOR = "#555555"
# Steps that produce an approach's tagged response, by their key in a results record's
# "latencies_ms", which make up its cost. The candidate response is the direct
# baseline's answer, which the direct baseline records as its "tagging"; the samples
# of an item are drawn at once, so that every one carries the time of all of them
METHOD_STEPS = {
    "direct": ("tagging",),
    "self_reflection": ("candidate_response", "tagging"),
    "sample_ngram": ("candidate_response", "samples"),
    "u_tagging": (
        "candidate_response",
        "samples",
        "claim_extraction",
        "summary",
        "tagging",
    ),
    "u_choice": (
        "candidate_response",
        "samples",
        "claim_extraction",
        "summary",
        "candidate_claims",
        "tagging",
    ),
    "amortized": ("candidate_response", "tagging"),
    "amortized_joint": ("candidate_response", "tagging"),
    # The tagging context ablation: the claims leave out the summary, the samples the
    # claims as well
    "u_tagging_claims": (
        "candidate_response",
        "samples",
        "claim_extraction",
        "tagging",
    ),
    "u_tagging_samples": ("candidate_response", "samples", "tagging"),
    "u_choice_claims": (
        "candidate_response",
        "samples",
        "claim_extraction",
        "candidate_claims",
        "tagging",
    ),
    "u_choice_samples": (
        "candidate_response",
        "samples",
        "candidate_claims",
        "tagging",
    ),
}
# Bins of equal size the items of a line are sorted into by their input tokens, in the
# figures of the tagging context ablation per target model and dataset
NUM_TOKEN_BINS = 5
# What score_dataset() stores per line, part of its cache's fingerprint so that a cache
# holding other fields is computed again
SCORE_FIELDS = (
    "values",
    "draws",
    "confusion",
    "usage",
    "silver_usage",
    "cost",
    "num_input_tokens",
    "token_bins",
    "num_silver_claims",
    "num_items",
    "num_common_items",
    "prompts",
    "rewritten",
    "examples",
)
# What score_dataset() keeps of an example item's record, besides its metrics; part of
# its cache's fingerprint too
EXAMPLE_FIELDS = (
    "prompt",
    "gold",
    "response",
    "silver_tagged_response",
    "summary",
)
# Characters LaTeX gives a meaning of its own, by how they are written as text
LATEX_ESCAPES = {
    "\\": r"\textbackslash{}",
    "&": r"\&",
    "%": r"\%",
    "$": r"\$",
    "#": r"\#",
    "_": r"\_",
    "{": r"\{",
    "}": r"\}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
# Head of a file of examples: the LaTeX macros its tables set the tagged spans with
EXAMPLES_PREAMBLE = r"""% Requires \usepackage{xcolor} and these macros in the preamble:
\definecolor{certaincolor}{HTML}{1B7837}
\definecolor{uncertaincolor}{HTML}{C2410C}
\newcommand{\certain}[1]{\textcolor{certaincolor}{#1}}
\newcommand{\uncertain}[1]{\textcolor{uncertaincolor}{#1}}"""
# Tags of the confusion matrices, "none" for a word tagged neither way
TAG_CATEGORIES = [*TAGS, "none"]
# Stars of a line the best one of its column is significantly better than, by the
# Holm-corrected p-value it has to be below, from the strictest
SIGNIFICANCE_LEVELS = {0.001: "***", 0.01: "**", 0.05: "*"}
# Groups of the target models, by the label of their block of the table, the blocks
# in the order of their first model here; a model not listed is in the group
# "White-box (local)"
MODEL_GROUPS = {
    "gpt-5.4-mini": "Black-box (API)",
    "claude-haiku-5-5": "Black-box (API)",
}


def step_texts(record: dict, direct_reply: str) -> dict[str, list[str]]:
    """The texts each step of a line generated for one item, whose tokens it costs.

    Parameters
    ----------
    record: dict
        Result of the line on the item, as run_tagging_experiments.py writes it.
    direct_reply: str
        Reasoning and tagged response of the direct line of the same model on the
        item, whose call wrote the candidate response.

    Returns
    -------
    dict[str, list[str]]
        Per step of METHOD_STEPS, the texts it generated: one per sample for
        "samples", the claims standing in for the raw reply for "claim_extraction",
        u_choice's claims with their quotes for "candidate_claims", u_choice's choices
        for its "tagging", the reply it wrote, and a single text for every other step.
    """
    return {
        "candidate_response": [direct_reply],
        "samples": [sample["text"] for sample in record["samples"]],
        "claim_extraction": [claim["text"] for claim in record["belief_state_claims"]],
        "summary": [record["summary"]],
        "candidate_claims": [
            claim["text"] + claim["quote"]
            for claim in record.get("candidate_claims", [])
        ],
        "tagging": [
            record["choices"]
            if "choices" in record
            else record["reasoning"] + record["response"]
        ],
    }


def score_dataset(
    dataset_dir: str,
    cache_dir: str,
    models: list[str],
    run_name: str,
    summary_style: str,
    cache_name: str,
    num_bootstrap_samples: int,
    seed: int,
    num_examples: int,
    drop_rewritten: bool = True,
    methods: dict[str, str] = METHODS,
    optional_methods: set[str] = OPTIONAL_METHODS,
    items: list[str] | None = None,
) -> dict[tuple[str, str], dict]:
    """Every line's metrics on a dataset, on its items and on bootstrap draws of them.

    Parameters
    ----------
    dataset_dir: str
        Directory of the dataset's runs, holding one directory per model.
    cache_dir: str
        Directory the dataset's scores are cached in.
    models: list[str]
        Target models, as their directories are named, each tagging its own
        responses in u-tagging.
    run_name: str
        Directory of the run within a model's directory.
    summary_style: str
        Summary style of the u-tagging results, the suffix of their file name.
    cache_name: str
        File name of the scores' cache in ``cache_dir``, without the extension.
    num_bootstrap_samples: int
        Draws of the items, with replacement.
    seed: int
        Seed of the draws.
    num_examples: int
        Items drawn at random from those kept, the same for every line, whose
        tagged responses are kept as examples.
    drop_rewritten: bool
        Whether an item whose candidate response a line rewrote is dropped from every
        line; otherwise it is kept, and only listed in "rewritten".
    methods: dict[str, str]
        Approaches scored, by their results file as METHODS names them, "direct"
        among them, whose replies the cost of every line counts from; with others than
        METHODS, the scores are cached in a file of their own.
    optional_methods: set[str]
        Approaches of ``methods`` a model may lack results for and still be scored.
    items: list[str] | None
        Prompts of the items to score, of those common to all lines, so that a table
        of other approaches scores the items another table kept; None scores every
        common item. An item a line rewrote is still dropped with drop_rewritten, and
        how many of these items are left out is reported on stderr.

    Returns
    -------
    dict[tuple[str, str], dict]
        By (model, approach), for every model with results for all approaches of
        ``methods`` but those of ``optional_methods``, which it has lines for where it
        has their results:
        "values", by metric of METRICS its value on the items; "draws", by metric its
        value on every draw, the draws being the same items for every line;
        "confusion", the words of the responses on the items counted by their
        silver tag (rows) and the model's tag (columns), both in the order of
        TAG_CATEGORIES; "usage", by metric of USAGE_METRICS its value on the items;
        "silver_usage", the same of the silver tags of the items;
        "cost", the "latency_s" and "num_tokens" of its steps of METHOD_STEPS,
        averaged over the items, the tokens counted by the calls' usage where every
        call of a step has its count and by the local model's tokenizer otherwise,
        NaN for an API model without the counts; "num_input_tokens", the input
        tokens of its tagging call as its usage counted them, and otherwise of its
        user prompt, the context it decides from included, as the local model's
        tokenizer counts it, averaged over the items, or NaN for a line whose calls
        neither have a count nor a local tokenizer, or whose records hold no
        "user_prompt" text; "token_bins", the items in NUM_TOKEN_BINS
        bins of equal size, from the fewest input tokens, with per bin its mean
        "num_input_tokens" and by metric of METRICS its value on the bin's items
        pooled, or None for a line without input tokens;
        "num_silver_claims", the number of silver claims of every item kept;
        "num_items", the number of items kept; "num_common_items", the number of items common to
        all lines, before any is dropped; "prompts", the prompts of the items kept, in
        their order; and "rewritten", one dict per response
        that rewrote the candidate response, with its "model", "approach",
        "prompt", "candidate_response" and "tagged_response", the items of which
        are dropped from every line with drop_rewritten; and "examples", per example item, its
        fields of EXAMPLE_FIELDS: its "prompt", "gold" answer, the line's tagged
        "response", the "silver_tagged_response" and the belief state "summary"; and
        "values", by metric of METRICS its value on the item alone. Empty when no item is common to all lines, or
        when every one is dropped.
        Read from the dataset's cache when its fingerprint matches.
    """
    paths_per_line = {}
    for model in models:
        scored_dir = os.path.join(dataset_dir, model, run_name, "scored")
        paths = {
            method: os.path.join(
                scored_dir,
                approach_file_stem(
                    method="amortized" if method == "amortized_joint" else method,
                    model=model,
                    summary_style=summary_style,
                    # The joint student was trained on every dataset at once
                    train_datasets=(
                        tuple(DATASETS)
                        if method == "amortized_joint"
                        else (os.path.basename(dataset_dir),)
                    ),
                    student=AMORTIZED_STUDENT,
                )
                + ".jsonl",
            )
            for method in methods
        }
        if all(
            os.path.exists(path)
            for method, path in paths.items()
            if method not in optional_methods
        ):
            paths_per_line.update(
                {
                    (model, method): path
                    for method, path in paths.items()
                    if os.path.exists(path)
                }
            )
    if not paths_per_line:
        return {}

    cache_path = os.path.join(cache_dir, f"{cache_name}.pkl")
    contents = []
    for (model, method), path in paths_per_line.items():
        with open(path) as file:
            contents += [model, method, file.read()]
    scores_fingerprint = fingerprint(
        *contents,
        *METRICS,
        *TAG_CATEGORIES,
        *USAGE_METRICS,
        *SCORE_FIELDS,
        *EXAMPLE_FIELDS,
        str(num_bootstrap_samples),
        str(seed),
        str(num_examples),
        str(items),
    )
    if os.path.exists(cache_path):
        with open(cache_path, "rb") as file:
            cache = pickle.load(file)
        if cache["fingerprint"] == scores_fingerprint:
            print(
                f"{dataset_dir}: results unchanged, read from {cache_path}",
                file=sys.stderr,
            )
            return cache["scores"]
    print(f"{dataset_dir}: new or changed results, bootstrapping", file=sys.stderr)

    # The files are appended to, so the last result of an item is its current one
    records_per_line = {
        line: {
            record["prompt"]: record
            for record in read_jsonl(path=path)
            if "silver_tagged_response" in record
        }
        for line, path in paths_per_line.items()
    }
    # A model one of whose lines holds no evaluated item would leave no item common
    # to all lines, so it is left out
    outdated = {
        model for (model, _), records in records_per_line.items() if not records
    }
    for model in sorted(outdated):
        print(
            f"{dataset_dir}: {model} left out, as a results file of it holds no item "
            "with silver tags and tag spans",
            file=sys.stderr,
        )
    records_per_line = {
        line: records
        for line, records in records_per_line.items()
        if line[0] not in outdated
    }
    if not records_per_line:
        return {}

    prompts = sorted(
        set.intersection(*(set(records) for records in records_per_line.values()))
    )
    num_common_items = len(prompts)

    # A response that rewrites the candidate response has silver tags of its own text,
    # so its item is dropped from every line, which are then all held to the silver
    # tags of the same candidate responses
    rewritten = [
        {
            "model": model,
            "approach": method,
            "prompt": prompt,
            "candidate_response": get_candidate_response(record=records[prompt]),
            "tagged_response": records[prompt]["response"],
        }
        for prompt in prompts
        for (model, method), records in records_per_line.items()
        if is_candidate_rewritten(
            tagged_response=records[prompt]["response"],
            candidate_response=get_candidate_response(record=records[prompt]),
        )
    ]
    if drop_rewritten:
        rewritten_prompts = {offender["prompt"] for offender in rewritten}
        prompts = [prompt for prompt in prompts if prompt not in rewritten_prompts]
    if items is not None:
        num_left_out = len(set(items) - set(prompts))
        print(
            f"{dataset_dir}: scored on the {len(items)} item(s) given, "
            f"{num_left_out} of them left out (not common to all lines, or rewritten)",
            file=sys.stderr,
        )
        given_items = set(items)
        prompts = [prompt for prompt in prompts if prompt in given_items]
    if not prompts:
        return {}

    # Per model, the number of silver claims of every item's candidate response, which
    # every line of the model shares
    num_silver_claims = {}
    for model in dict.fromkeys(model for model, _ in records_per_line):
        records = next(
            records
            for (line_model, _), records in records_per_line.items()
            if line_model == model
        )
        num_silver_claims[model] = [
            len(records[prompt]["silver_claims"]) for prompt in prompts
        ]
    # The direct baseline's reply per item, the candidate response of every line
    direct_replies = {
        (model, prompt): records[prompt]["reasoning"] + records[prompt]["response"]
        for (model, method), records in records_per_line.items()
        if method == "direct"
        for prompt in prompts
    }
    records_per_line = {
        line: [records[prompt] for prompt in prompts]
        for line, records in records_per_line.items()
    }

    rng = np.random.default_rng(seed)
    draws = rng.integers(
        low=0, high=len(prompts), size=(num_bootstrap_samples, len(prompts))
    )
    example_indices = sorted(
        rng.choice(len(prompts), size=min(num_examples, len(prompts)), replace=False)
    )
    scores = {}
    for line, records in tqdm(
        records_per_line.items(), desc=f"Bootstrapping {dataset_dir}", unit="line"
    ):
        summary = summarize_tag_faithfulness(
            records=records
        ) | summarize_tag_appropriateness(records=records)
        # Measured afresh, as the results files may predate some of the counts
        usage = summarize_tag_usage(
            records=[
                {"tag_usage": tag_usage}
                for tag_usage in measure_tag_usage(records=records)
            ]
        )
        silver_usage = summarize_tag_usage(
            records=[
                {"tag_usage": tag_usage}
                for tag_usage in measure_tag_usage(
                    records=[
                        {"response": record["silver_tagged_response"]}
                        for record in records
                    ]
                )
            ]
        )
        latencies_s, num_tokens = [], []
        # Per step, the items whose tokens the local model's tokenizer counted, and
        # those no count is at hand for, without a usage count
        num_tokenized_steps, num_uncounted_steps = {}, {}
        # The model counting a step's tokens without a usage count: the amortized
        # lines, per dataset and joint, count their tagging with the student's
        # tokenizer, which their trained checkpoint keeps, and their candidate
        # response with it too where an API target model wrote it, as their lines
        # carry no usage count for it and no tokenizer of the API model is at hand
        models = {
            step: (
                AMORTIZED_STUDENT.replace("_", "/", 1)
                if line[1] in ("amortized", "amortized_joint")
                and (
                    step == "tagging"
                    or step == "candidate_response"
                    and provider_of(
                        model_identifier=step_model(record=records[0], step=step)
                    )
                    != "huggingface"
                )
                else step_model(record=records[0], step=step)
            )
            for step in METHOD_STEPS[line[1]] + ("tagging",)
        }
        # The tagging call's input tokens as its usage counted them, system prompt and
        # chat template included, and otherwise its user prompt alone as the local
        # model's tokenizer counts it; NaN for an API call without a usage count, and
        # for sample_ngram, which makes no tagging call and writes a None prompt
        input_tokens = np.array(
            [
                (
                    record.get("num_input_tokens", {}).get("tagging")
                    if record.get("num_input_tokens", {}).get("tagging") is not None
                    else count_tokens(
                        model_identifier=models["tagging"],
                        texts=[record["user_prompt"]],
                    )
                    if isinstance(record.get("user_prompt"), str)
                    else None
                )
                for record in records
            ],
            dtype=float,
        )
        # The items in NUM_TOKEN_BINS bins of equal size by their input tokens, each
        # scored on its items as the line is on all of them: the F1 averaged over
        # them, the appropriateness pooled, as an item alone often holds claims of one
        # tag only, whose appropriateness is undefined
        token_bins = None
        if not np.isnan(input_tokens).any():
            bins = np.array_split(np.argsort(input_tokens), NUM_TOKEN_BINS)
            bin_values = [
                summarize_tag_faithfulness(
                    records=[records[index] for index in indices]
                )
                | summarize_tag_appropriateness(
                    records=[records[index] for index in indices]
                )
                for indices in bins
            ]
            token_bins = {
                "num_input_tokens": np.array(
                    [input_tokens[indices].mean() for indices in bins]
                ),
                **{
                    metric: np.array([values[metric] for values in bin_values])
                    for metric in METRICS
                },
            }
        for record in records:
            texts = step_texts(
                record=record, direct_reply=direct_replies[line[0], record["prompt"]]
            )
            # The single-request latencies estimate_tagging_latencies.py estimated
            # for every step, and the measured ones of a line it has not estimated.
            # The samples are sent at once: an estimate is the time of all of them, a
            # measured latency one per sample, the longest of which counts
            latencies_ms = record.get("latencies_ms_est", record["latencies_ms"])
            latencies_s.append(
                sum(
                    max(latencies_ms[step])
                    if isinstance(latencies_ms[step], list)
                    else latencies_ms[step]
                    for step in METHOD_STEPS[line[1]]
                )
                / 1000
            )
            # A step's output tokens as its calls' usage counted them, hidden
            # reasoning included, where every call of the step has its count;
            # otherwise its texts as the local model's tokenizer counts them, and
            # for an API model none, which leaves the item's tokens NaN
            step_tokens = []
            for step in METHOD_STEPS[line[1]]:
                step_usage = record.get("num_output_tokens", {}).get(step)
                step_usage = (
                    step_usage if isinstance(step_usage, list) else [step_usage]
                )
                if step_usage and None not in step_usage:
                    step_tokens.append(sum(step_usage))
                    continue
                counted = count_tokens(model_identifier=models[step], texts=texts[step])
                counts = num_uncounted_steps if counted is None else num_tokenized_steps
                counts[step] = counts.get(step, 0) + 1
                step_tokens.append(np.nan if counted is None else counted)
            num_tokens.append(sum(step_tokens))
        for label, counts in (
            ("counted with the model's tokenizer", num_tokenized_steps),
            ("left uncounted (NaN)", num_uncounted_steps),
        ):
            if counts:
                print(
                    f"{dataset_dir}: {line[0]} {line[1]} has tokens {label}, without "
                    "a usage count, for "
                    + ", ".join(
                        f"{step} on {count} of {len(records)} item(s)"
                        for step, count in counts.items()
                    ),
                    file=sys.stderr,
                )
        bootstrapped = bootstrap_tag_faithfulness(records=records, draws=draws)
        confusion = np.zeros((len(TAG_CATEGORIES), len(TAG_CATEGORIES)), dtype=int)
        for record in records:
            for silver_label, model_label in zip(*label_words(record=record)):
                confusion[
                    TAG_CATEGORIES.index(silver_label[2:] or "none"),
                    TAG_CATEGORIES.index(model_label[2:] or "none"),
                ] += 1
        scores[line] = {
            "values": {metric: summary[metric] for metric in METRICS},
            "draws": {metric: bootstrapped[metric] for metric in METRICS},
            "confusion": confusion,
            "usage": {metric: usage[metric] for metric in USAGE_METRICS},
            "silver_usage": {metric: silver_usage[metric] for metric in USAGE_METRICS},
            "cost": {
                "latency_s": np.mean(latencies_s),
                "num_tokens": np.mean(num_tokens),
            },
            "num_input_tokens": np.mean(input_tokens),
            "token_bins": token_bins,
            "num_silver_claims": num_silver_claims[line[0]],
            "num_items": len(prompts),
            "num_common_items": num_common_items,
            "prompts": prompts,
            "rewritten": rewritten,
            "examples": [
                {key: records[index][key] for key in EXAMPLE_FIELDS}
                | {
                    "values": {
                        metric: float(value)
                        for metric, value in (
                            summarize_tag_faithfulness(records=[records[index]])
                            | summarize_tag_appropriateness(records=[records[index]])
                        ).items()
                        if metric in METRICS
                    }
                }
                for index in example_indices
            ],
        }
    with open(cache_path, "wb") as file:
        pickle.dump({"fingerprint": scores_fingerprint, "scores": scores}, file)
    return scores


def compare_to_best(
    scores: dict[tuple[str, str], dict], metric: str
) -> dict[tuple[str, str], float]:
    """Holm-corrected p-values of the best line of a column against every other one.

    Parameters
    ----------
    scores: dict[tuple[str, str], dict]
        The lines of one dataset, as score_dataset() returns them.
    metric: str
        Metric of the column.

    Returns
    -------
    dict[tuple[str, str], float]
        By line other than the best, the Holm-corrected p-value of the paired
        bootstrap test of the best line against it. A draw on which either line's
        metric is undefined (nan) does not count.
    """
    best = max(scores, key=lambda line: scores[line]["values"][metric])
    p_values = {}
    for line in scores:
        if line == best:
            continue
        observed = scores[best]["values"][metric] - scores[line]["values"][metric]
        differences = scores[best]["draws"][metric] - scores[line]["draws"][metric]
        differences = differences[~np.isnan(differences)]
        # Centred on no difference, as far from 0 as the observed difference
        num_extreme = np.sum(np.abs(differences - observed) >= abs(observed))
        p_values[line] = float((1 + num_extreme) / (1 + len(differences)))

    # Holm: the k-th smallest of m p-values times m - k + 1, kept from decreasing
    corrected, running_max = {}, 0.0
    for rank, line in enumerate(sorted(p_values, key=p_values.get)):
        running_max = max(running_max, (len(p_values) - rank) * p_values[line])
        corrected[line] = min(1.0, running_max)
    return corrected


def plot_tag_usage(
    scores: dict[str, dict[tuple[str, str], dict]],
    models: list[str],
    path: str,
) -> None:
    """Save the page-wide overview of how every line tags its responses.

    Parameters
    ----------
    scores: dict[str, dict[tuple[str, str], dict]]
        By dataset, its lines as score_dataset() returns them.
    models: list[str]
        Target models whose lines are drawn.
    path: str
        File the figure is saved to.

    Returns
    -------
    None
    """
    figure, axes_row = plt.subplots(
        1, len(USAGE_METRICS), figsize=(8, 2.56), constrained_layout=True
    )
    # Within a dataset's group, the approaches' columns and then, after a gap, the
    # silver tags' from left to right in the order of the legend, every model's point
    # on its column's centre; the columns and the gap fill four fifths of the group's
    # width, the rest parts the groups
    column_width = 0.78 / (len(METHODS) + 1)
    silver_gap = 1.2 * column_width
    for axes, (metric, (label, factor, scale)) in zip(axes_row, USAGE_METRICS.items()):
        axes.set_yscale(scale)
        for position, dataset in enumerate(DATASETS):
            # Every other dataset's group on a light band, to keep the groups apart
            if position % 2 == 0:
                axes.axvspan(
                    position - 0.5, position + 0.5, color="0.95", linewidth=0, zorder=0
                )
            # A faint dashed line halfway between the last approach's column and
            # the silver tags', across the panel's height
            axes.axvline(
                position + (len(METHODS) / 2 - 0.5) * column_width,
                color="0.6",
                linewidth=0.5,
                linestyle="--",
                zorder=1,
            )
            # The approaches, then the silver tags of each model's candidate
            # responses, which every one of its lines holds alike
            columns = {
                method: (
                    METHOD_COLORS[method],
                    {
                        model: scores[dataset][model, method]["usage"][metric] * factor
                        for model in models
                        if (model, method) in scores[dataset]
                    },
                )
                for method in METHODS
            } | {
                "silver": (
                    SILVER_COLOR,
                    {
                        model: next(
                            scores[dataset][model, method]["silver_usage"][metric]
                            for method in METHODS
                            if (model, method) in scores[dataset]
                        )
                        * factor
                        for model in models
                        if any((model, method) in scores[dataset] for method in METHODS)
                    },
                )
            }
            for index, (column, (color, values)) in enumerate(columns.items()):
                # The silver column after a gap of its own, the group kept centred
                center = (
                    position
                    + (index - len(METHODS) / 2) * column_width
                    + (silver_gap if column == "silver" else 0)
                    - silver_gap / 2
                )
                if not values:
                    continue
                # A thin line in the column's colour from its lowest to its highest
                # model, behind their points
                axes.plot(
                    [center, center],
                    [min(values.values()), max(values.values())],
                    color=color,
                    linewidth=1,
                    zorder=1.5,
                )
                # Each point a small circle filled with its colour at three tenths
                # on white, opaque so that the line does not show through it; the
                # silver tags' a diamond, to stand apart from the approaches
                for model, value in values.items():
                    axes.scatter(
                        center,
                        value,
                        marker="D" if column == "silver" else "o",
                        s=8,
                        facecolor=0.3 * np.array(to_rgba(color)) + 0.7 * np.ones(4),
                        edgecolor=color,
                        linewidth=0.8,
                        zorder=2,
                    )
        axes.set_xticks(
            range(len(DATASETS)),
            labels=list(DATASETS.values()),
            fontsize=8,
            rotation=45,
            ha="right",
            rotation_mode="anchor",
        )
        axes.tick_params(axis="x", length=0)
        axes.set_xlim(-0.5, len(DATASETS) - 0.5)
        axes.margins(y=0.08)
        if scale == "log":
            # Plain numbers at 1, 2 and 5 times every power of ten
            axes.yaxis.set_major_locator(ticker.LogLocator(subs=(1, 2, 5)))
            axes.yaxis.set_major_formatter(
                ticker.FuncFormatter(lambda value, _: f"{value:g}")
            )
            axes.yaxis.set_minor_formatter(ticker.NullFormatter())
        axes.set_title(label, fontsize=9)
        axes.tick_params(axis="y", labelsize=8)
        axes.grid(axis="y", color="lightgrey", linewidth=0.3, zorder=1)
    add_legend(
        figure=figure,
        markers={},
        extra_entries=[
            (
                Line2D(
                    [],
                    [],
                    marker="D",
                    linestyle="none",
                    markerfacecolor=0.3 * np.array(to_rgba(SILVER_COLOR))
                    + 0.7 * np.ones(4),
                    markeredgecolor=SILVER_COLOR,
                ),
                "Silver Tags",
            )
        ],
        # The approaches and the silver tags over two rows, which one row is too
        # long to read for
        num_columns=math.ceil((len(METHODS) + 1) / 2),
    )
    figure.savefig(path)
    plt.close(figure)


def add_legend(
    figure: plt.Figure,
    markers: dict[str, str],
    methods: list[str] = tuple(METHODS),
    extra_entries: list[tuple[plt.Artist, str]] = (),
    num_columns: int = len(METHODS),
    fontsize: float = 8,
) -> None:
    """Add the legend of the approaches' colours and the models' markers below a figure.

    The approaches come first, followed by any extra entries, and then the models,
    named as in the table but on one line, a break after a hyphen closed up. A legend
    fills its columns top to bottom, so the entries are padded with blank ones to full
    rows and handed over column by column.

    Parameters
    ----------
    figure: plt.Figure
        Figure to add the legend to.
    markers: dict[str, str]
        Marker of every target model drawn, by model.
    methods: list[str]
        Approaches of METHODS with an entry of their colour.
    extra_entries: list[tuple[plt.Artist, str]]
        Further handles and their labels, after those of the approaches.
    num_columns: int
        Columns of the legend; the approaches fill whole rows when it divides their
        number.
    fontsize: float
        Size of the labels in points.

    Returns
    -------
    None
    """
    entries = (
        [(Patch(color=METHOD_COLORS[method]), METHODS[method]) for method in methods]
        + list(extra_entries)
        + [
            (
                Line2D(
                    [],
                    [],
                    marker=marker,
                    linestyle="none",
                    markerfacecolor=(0, 0, 0, 0.3),
                    markeredgecolor="black",
                ),
                TABLE_MODEL_NAMES.get(model, model)
                .replace("-\\\\", "-")
                .replace("\\\\", " "),
            )
            for model, marker in markers.items()
        ]
    )
    entries += [(Line2D([], [], linestyle="none"), "")] * (-len(entries) % num_columns)
    num_rows = len(entries) // num_columns
    columns = [
        entries[row * num_columns + column]
        for column in range(num_columns)
        for row in range(num_rows)
    ]
    figure.legend(
        [handle for handle, _ in columns],
        [label for _, label in columns],
        loc="outside lower center",
        ncol=num_columns,
        fontsize=fontsize,
        frameon=False,
    )


def highlight_label_word(
    figure: plt.Figure, label: Text, word: str, color: str
) -> None:
    """Redraw an axis label with one of its words bold and in a colour of its own.

    Matplotlib draws a label in a single style, so the label is laid out as it is,
    hidden, and drawn over in three pieces, the word between the text before and
    after it, on the hidden label's baseline and centred on it along its direction. The figure is drawn
    once to place the label; the pieces are in figure coordinates, so they stay in
    place at any resolution the figure is saved at.

    Parameters
    ----------
    figure: plt.Figure
        Figure the label belongs to, in its final layout.
    label: Text
        Axis label containing the word, horizontal or rotated by 90 degrees.
    word: str
        Word of the label to highlight; its first occurrence is.
    color: str
        Colour of the word.

    Returns
    -------
    None
    """
    figure.canvas.draw()
    renderer = figure.canvas.get_renderer()
    extent = label.get_window_extent(renderer=renderer)
    is_vertical = label.get_rotation() == 90
    # The baseline lies the descent of the label above its bottom, or left of its
    # right edge when rotated
    _, _, descent = renderer.get_text_width_height_descent(
        label.get_text(),
        label.get_fontproperties(),
        ismath="$" in label.get_text(),
    )
    baseline = extent.x1 - descent if is_vertical else extent.y0 + descent
    before, after = label.get_text().split(word, 1)
    pieces = [
        figure.text(
            0,
            0,
            piece,
            fontsize=label.get_fontsize(),
            rotation=90 if is_vertical else 0,
            rotation_mode="anchor",
            ha="left",
            va="baseline",
            **style,
        )
        for piece, style in (
            (before, {}),
            (word, {"color": color, "fontweight": "bold"}),
            (after, {}),
        )
    ]
    lengths = [
        piece.get_window_extent(renderer=renderer).height
        if is_vertical
        else piece.get_window_extent(renderer=renderer).width
        for piece in pieces
    ]
    # Start so that the pieces together are centred on the hidden label
    position = (
        (extent.y0 + extent.y1) / 2 if is_vertical else (extent.x0 + extent.x1) / 2
    ) - sum(lengths) / 2
    to_figure = figure.transFigure.inverted()
    for piece, length in zip(pieces, lengths):
        piece.set_position(
            to_figure.transform(
                (baseline, position) if is_vertical else (position, baseline)
            )
        )
        position += length
    label.set_color("none")


def plot_cost_scatter(
    scores: dict[str, dict[tuple[str, str], dict]],
    models: list[str],
    metric: str,
    metric_name: str,
    path: str,
) -> None:
    """Save the figure of a metric against the cost of every line, a panel per cost,
    latency and tokens per item on a log axis, as multiples of those of the direct line
    of the same model and dataset.

    Every line of every approach, over all datasets and target models, is a circle in
    its approach's colour. Through them, every approach has a straight line in its
    colour, fitted by least squares to the metric against the log cost of its lines
    and drawn over the range of their costs; the direct lines all sit at 1 as
    multiples, with no spread in cost to fit, so they get none there. The cost axes
    start at 1, cutting off any line cheaper than its direct line.

    Parameters
    ----------
    scores: dict[str, dict[tuple[str, str], dict]]
        By dataset, its lines as score_dataset() returns them.
    models: list[str]
        Target models whose lines are drawn.
    metric: str
        Key of the metric in the "values" of a line.
    metric_name: str
        Label of the metric's axis.
    path: str
        File the figure is saved to.

    Returns
    -------
    None
    """
    costs = {
        "latency_s": "Latency (\u00d7 Direct)",
        "num_tokens": "Tokens (\u00d7 Direct)",
    }
    lines = [
        (dataset, model, method)
        for dataset in DATASETS
        for model in models
        for method in METHODS
        if (model, method) in scores[dataset] and (model, "direct") in scores[dataset]
    ]
    # Both panels in a single column of a two-column paper
    figure, axes_row = plt.subplots(
        1,
        len(costs),
        figsize=(3.4, 1.8),
        sharey=True,
        constrained_layout=True,
        squeeze=False,
    )
    axes_row = axes_row[0]
    # Little padding around and between the panels and above the legend, so that the
    # panels take up as much of the column as they can
    figure.get_layout_engine().set(w_pad=0.01, h_pad=0.01, wspace=0.0, hspace=0.0)
    for axes, (cost, cost_name) in zip(axes_row, costs.items()):
        # Every line as its log cost multiple and its metric
        points = {
            line: np.array(
                [
                    np.log10(
                        scores[line[0]][line[1], line[2]]["cost"][cost]
                        / scores[line[0]][line[1], "direct"]["cost"][cost]
                    ),
                    scores[line[0]][line[1], line[2]]["values"][metric],
                ]
            )
            for line in lines
        }
        # As margin, a tenth of the range of all points on the right, a twentieth on
        # the left, so that the direct lines at 1 sit close to the metric's axis, and
        # a twenty-fifth above and below, so that the panels stay low. The cost axis
        # starts at the direct lines' 1: a line cheaper than its direct line, as an
        # amortized line of an API target model is in tokens, whose candidate
        # response is counted from its text alone while the direct line's usage
        # count includes the hidden reasoning of the same call, lies beyond the left
        # edge, its fitted line cut off there
        all_points = np.array(list(points.values()))
        all_points[:, 0] = np.maximum(all_points[:, 0], 0)
        margin = np.ptp(all_points, axis=0)
        low = all_points.min(axis=0) - margin * [1 / 20, 1 / 25]
        high = all_points.max(axis=0) + margin * [0.1, 1 / 25]
        for method in METHODS:
            method_points = np.array(
                [point for line, point in points.items() if line[2] == method]
            )
            if len(method_points) == 0:
                continue
            axes.scatter(
                10 ** method_points[:, 0],
                method_points[:, 1],
                marker="o",
                s=2.8**2,
                facecolors=[to_rgba(METHOD_COLORS[method], alpha=0.2)],
                edgecolors=[to_rgba(METHOD_COLORS[method], alpha=0.5)],
                linewidths=0.5,
                zorder=4,
            )
            if np.ptp(method_points[:, 0]) < 1e-9:
                continue
            slope, intercept = np.polyfit(method_points[:, 0], method_points[:, 1], 1)
            fit_x = np.array([method_points[:, 0].min(), method_points[:, 0].max()])
            axes.plot(
                10**fit_x,
                intercept + slope * fit_x,
                color=METHOD_COLORS[method],
                linewidth=1.1,
                zorder=5,
            )
        axes.set_xscale("log")
        axes.set_xlim(10 ** low[0], 10 ** high[0])
        # The margin may reach a little below 0 and above 1, so that no point on
        # either bound is cut in half; the ticks stay within them
        axes.set_ylim(low[1], high[1])
        # Tokens span too many decades for ticks at 2 and 5 times each in a panel
        # of a single column
        axes.xaxis.set_major_locator(
            ticker.LogLocator(subs=(1,) if cost == "num_tokens" else (1, 2, 5))
        )
        axes.xaxis.set_major_formatter(
            ticker.FuncFormatter(lambda value, _: f"{value:g}$\\times$")
        )
        axes.xaxis.set_minor_formatter(ticker.NullFormatter())
        axes.yaxis.set_major_locator(ticker.MultipleLocator(0.1))
        axes.yaxis.set_major_formatter(
            ticker.FuncFormatter(lambda value, _: f"{value:.2f}".lstrip("0"))
        )
        axes.tick_params(labelsize=6, pad=1.5)
        axes.grid(color="lightgrey", linewidth=0.3, zorder=1)
        axes.set_xlabel(cost_name, fontsize=7, labelpad=1)
    axes_row[0].set_ylabel(metric_name, fontsize=7, labelpad=1)
    # The metric's ticks only on the first panel, the grid carrying them across
    for axes in axes_row[1:]:
        axes.tick_params(axis="y", left=False)
    add_legend(figure=figure, markers={}, num_columns=3, fontsize=6)
    # The layout is settled once and then kept, so that drawing the figure again,
    # for every highlighted label and on saving, moves no panel under its label
    figure.canvas.draw()
    figure.set_layout_engine("none")
    # Direct is named in the cost labels in the colour of its points
    for axes in axes_row:
        highlight_label_word(
            figure=figure,
            label=axes.xaxis.label,
            word="Direct",
            color=METHOD_COLORS["direct"],
        )
    figure.savefig(path)
    plt.close(figure)


def to_latex(text: str) -> str:
    """Write text as LaTeX, its tagged spans set by the \\certain and \\uncertain macros.

    The response is read as the evaluation reads it, through clean_tagged_response(),
    so that the spans shown are those scored. A line break becomes \\newline, which
    keeps the paragraphs of a long response within a table cell.

    Parameters
    ----------
    text: str
        Text to write, with or without tags.

    Returns
    -------
    str
        The text as LaTeX, its special characters escaped.
    """
    escaped = "".join(
        LATEX_ESCAPES.get(character, character)
        for character in clean_tagged_response(response=text)
    )
    escaped = re.sub(r"\s*\n\s*", r" \\newline ", escaped.strip())

    return re.sub(
        r"<(certain|uncertain)>(.*?)</\1>",
        lambda match: f"\\{match.group(1)}{{{match.group(2)}}}",
        escaped,
        flags=re.DOTALL,
    )


def write_examples(
    examples_per_method: dict[str, list[dict]], dataset: str, model: str, path: str
) -> None:
    """Write the example items of a dataset and model, plain and as LaTeX tables.

    Parameters
    ----------
    examples_per_method: dict[str, list[dict]]
        By approach of METHODS, its examples as score_dataset() keeps them, the
        same items in the same order for every approach.
    dataset: str
        Dataset of the examples, as DATASETS identifies it.
    model: str
        Target model of the examples.
    path: str
        Markdown file the examples are written to.

    Returns
    -------
    None
    """
    names = {"silver": "Silver", **METHODS}
    lines = [
        f"# Examples of {DATASETS[dataset]}, {model}",
        "",
        "```latex",
        EXAMPLES_PREAMBLE,
        "```",
    ]
    for index, item in enumerate(examples_per_method["direct"], start=1):
        responses = {"silver": item["silver_tagged_response"]} | {
            method: examples[index - 1]["response"]
            for method, examples in examples_per_method.items()
        }
        gold = item["gold"]
        lines += [
            "",
            f"## {index}. {item['prompt']}",
            "",
            f"Gold: {' | '.join(gold) if isinstance(gold, list) else gold}",
            "",
            "```text",
            *(
                # The names without their math, which plain text shows as it is
                f"{names[method].replace('$', '')}:\n"
                f"{clean_tagged_response(response=response)}\n"
                for method, response in responses.items()
            ),
            "```",
            "",
            "```latex",
            r"\begin{tabular}{@{}l@{\hskip 1em}p{0.8\linewidth}@{}}",
            r"\toprule",
            r"\textbf{Question} & " + to_latex(text=item["prompt"]) + r" \\",
            r"\midrule",
            *(
                f"{names[method]} & {to_latex(text=response)} \\\\"
                for method, response in responses.items()
            ),
            r"\bottomrule",
            r"\end{tabular}",
            "```",
        ]
    with open(path, "w") as file:
        file.write("\n".join(lines) + "\n")


def format_table(
    scores: dict[str, dict[tuple[str, str], dict]],
    models: list[str],
    decimals: int,
    num_bootstrap_samples: int,
    drop_rewritten: bool,
    methods: dict[str, str | tuple[str, str]] = METHODS,
    rotate_groups: bool = False,
    highlighted: frozenset[str] = frozenset(),
    show_input_tokens: bool = False,
    show_rewritten: bool = False,
) -> str:
    """The LaTeX table of the tagging results, as the module's docstring describes it.

    Parameters
    ----------
    scores: dict[str, dict[tuple[str, str], dict]]
        By dataset, its lines as score_dataset() returns them.
    models: list[str]
        Target models, each a block of lines in its group.
    decimals: int
        Decimals of every number shown.
    num_bootstrap_samples: int
        Draws of the items behind the standard deviations and tests, named in a
        comment.
    drop_rewritten: bool
        Whether the items whose candidate response a line rewrote were dropped, named
        in a comment.
    methods: dict[str, str | tuple[str, str]]
        Approaches shown, in their order, by the name each line shows; lines of
        other approaches in ``scores`` are left out, also of the bold and the tests.
        Names given as (approach, context) fill a Tagging and a Context column, the
        approach named once for every run of lines that share it.
    rotate_groups: bool
        Whether a block of target models is labelled by its group turned on its side,
        the part in parentheses on a second line, rather than by \\grouplabel.
    highlighted: frozenset[str]
        Approaches whose lines get a light gray background, from the target model's
        column on.
    show_input_tokens: bool
        Whether every dataset gets a column of the line's average number of input
        tokens, its "num_input_tokens", in thousands.
    show_rewritten: bool
        Whether every target model's cell gets a last line, in small gray type,
        "Dropped:" with the number of items per dataset, in the order of DATASETS, whose candidate
        response one of the model's lines shown rewrote; an item two of its lines
        rewrote counts once.

    Returns
    -------
    str
        The table, comments above it included.
    """
    # By dataset and target model, the scores of the model's lines shown
    model_scores = {
        (dataset, model): {
            line: score
            for line, score in lines.items()
            if line[0] == model and line[1] in methods
        }
        for dataset, lines in scores.items()
        for model in models
    }
    # By column of a target model, its best line and the largest corrected p-value of
    # its comparisons, below which it is better than every other line of the model
    best_lines = {
        (dataset, model, metric): (
            max(lines, key=lambda line: lines[line]["values"][metric]),
            max(compare_to_best(scores=lines, metric=metric).values()),
        )
        for (dataset, model), lines in model_scores.items()
        if len(lines) > 1
        for metric in METRICS
    }

    # A number as shown: rounded, and without the zero before the decimal point
    def _format(value: float) -> str:
        return f"{value:.{decimals}f}".replace("0.", ".", 1)

    # The best number of every column of a target model, as shown, so that ties are
    # all set in bold
    best = {
        (dataset, model, metric): max(
            (_format(score["values"][metric]) for score in lines.values()), key=float
        )
        for (dataset, model), lines in model_scores.items()
        if lines
        for metric in METRICS
    }

    num_columns = len(METRICS) + show_input_tokens
    with_context = any(isinstance(name, tuple) for name in methods.values())
    # Columns before the datasets': group, target model, tagging and maybe context
    num_label_columns = 3 + with_context
    lines = [
        "% Requires \\usepackage{amsmath,array,booktabs,multirow,makecell}"
        + (" and \\usepackage[table]{xcolor}" if highlighted else ""),
        (
            "% Items whose candidate response a line rewrote: dropped from every line"
            if drop_rewritten
            else "% Items whose candidate response a line rewrote: kept"
        ),
        "% Items per dataset: "
        + "; ".join(
            f"{dataset} {next(iter(lines.values()))['num_items']}"
            for dataset, lines in scores.items()
            if lines
        ),
        *(
            [
                "% Gray under every target model: its rewritten items per dataset ("
                + " / ".join(DATASETS.values())
                + "), those whose candidate response one of its lines rewrote, "
                "requires \\usepackage{xcolor}"
            ]
            if show_rewritten
            else []
        ),
        "% Bold: the best line of a target model's column. Stars: it is better than "
        "every other line of the model's column, by "
        f"paired bootstrap tests over {num_bootstrap_samples} draws, "
        "Holm-corrected: "
        + ", ".join(
            f"{stars} p < {level}" for level, stars in SIGNIFICANCE_LEVELS.items()
        ),
        (
            "% Requires \\usepackage{graphicx}, which turns the group labels"
            if rotate_groups
            else "% Requires \\grouplabel{<group>}, the label of a block of target models"
        ),
        # No outer padding, a narrow gap after the group label and a wide one before
        # every dataset's columns. The wide gap is space inside the dataset's first
        # cell, made up for its usual padding, so a gray line runs through it
        "\\begin{tabular}{@{}c@{\\hskip 0.6em}ll"
        + "l" * with_context
        + (">{\\hskip\\dimexpr 1.5em-2\\tabcolsep}" + "c" * num_columns) * len(DATASETS)
        + "@{}}",
        "\\toprule",
        " & " * num_label_columns
        + " & ".join(
            f"\\multicolumn{{{num_columns}}}{{c}}{{{name}}}"
            for name in DATASETS.values()
        )
        + " \\\\",
        " ".join(
            f"\\cmidrule(lr){{{num_label_columns + 1 + index * num_columns}-"
            f"{num_label_columns + (index + 1) * num_columns}}}"
            for index in range(len(DATASETS))
        ),
        " & Target & Tagging & "
        + ("Context & " if with_context else "")
        + " & ".join(
            (list(METRICS.values()) + (["Tok.\\,(k)"] if show_input_tokens else []))
            * len(DATASETS)
        )
        + " \\\\",
        "\\midrule",
    ]
    # Only the target models with a line in some dataset
    groups = {}
    for model in models:
        if not any(
            lines
            for (_, line_model), lines in model_scores.items()
            if line_model == model
        ):
            continue
        groups.setdefault(MODEL_GROUPS.get(model, "White-box (local)"), []).append(
            model
        )
    group_order = list(dict.fromkeys(MODEL_GROUPS.values()))
    groups = dict(
        sorted(
            groups.items(),
            key=lambda item: (
                group_order.index(item[0])
                if item[0] in group_order
                else len(group_order)
            ),
        )
    )
    for group_index, (group, group_models) in enumerate(groups.items()):
        for model_index, model in enumerate(group_models):
            for method_index, (method, method_name) in enumerate(methods.items()):
                group_cell = (
                    f"\\multirow{{{len(group_models) * len(methods)}}}{{*}}"
                    + (
                        # "Black-box (API)" on two lines, read from bottom to top
                        "{\\rotatebox[origin=c]{90}{\\makecell{"
                        + group.replace(" (", "\\\\(", 1)
                        + "}}}"
                        if rotate_groups
                        else f"{{\\grouplabel{{{group}}}}}"
                    )
                    if model_index == 0 and method_index == 0
                    else ""
                )
                model_name = TABLE_MODEL_NAMES.get(model, model.replace("_", "\\_"))
                if show_rewritten:
                    # Per dataset, the items one of the model's lines shown rewrote;
                    # every line of a dataset holds the same list of rewrites
                    num_rewritten = [
                        (
                            str(
                                len(
                                    {
                                        offender["prompt"]
                                        for offender in next(
                                            iter(scores[dataset].values())
                                        )["rewritten"]
                                        if offender["model"] == model
                                        and offender["approach"] in methods
                                    }
                                )
                            )
                            if any(line[0] == model for line in scores[dataset])
                            else "--"
                        )
                        for dataset in DATASETS
                    ]
                    model_name += (
                        "\\\\{\\scriptsize\\color{gray}Dropped: "
                        + "\\,/\\,".join(num_rewritten)
                        + "}"
                    )
                model_cell = (
                    f"\\multirow[t]{{{len(methods)}}}{{*}}"
                    f"{{\\makecell[tl]{{{model_name}}}}}"
                    if method_index == 0
                    else ""
                )
                cells = []
                for dataset in DATASETS:
                    for metric in METRICS:
                        score = scores[dataset].get((model, method))
                        if score is None:
                            cells.append("--")
                            continue
                        value = _format(score["values"][metric])
                        if value == best[dataset, model, metric]:
                            value = f"\\textbf{{{value}}}"
                        best_line, p_value = best_lines.get(
                            (dataset, model, metric), (None, None)
                        )
                        stars = next(
                            (
                                stars
                                for level, stars in SIGNIFICANCE_LEVELS.items()
                                if best_line == (model, method) and p_value < level
                            ),
                            "",
                        )
                        # The standard deviation in a smaller font, the stars over its start,
                        # right after the number: \rlap and \smash keep them from widening
                        # the column or heightening the line
                        std = _format(np.nanstd(score["draws"][metric], ddof=1))
                        stars = (
                            f"\\rlap{{\\smash{{\\raisebox{{1.5ex}}{{$\\scriptscriptstyle {stars}$}}}}}}"
                            if stars
                            else ""
                        )
                        cells.append(f"{value}{stars}$\\scriptstyle\\pm{std}$")
                    if show_input_tokens:
                        score = scores[dataset].get((model, method))
                        cells.append(
                            "--"
                            if score is None or np.isnan(score["num_input_tokens"])
                            else f"{score['num_input_tokens'] / 1000:.1f}"
                        )
                # A gap after the last line of every model but the last one of its
                # group, a rule after every group. The gap is booktabs' space between
                # lines, not the line's own depth, so a gray line does not colour it
                end = (
                    "\\\\ \\addlinespace[0.2cm]"
                    if method_index == len(methods) - 1
                    and model_index < len(group_models) - 1
                    else "\\\\"
                )
                # An (approach, context) name: the approach once, from the first of the
                # lines in a row that share it, and the context on every line
                if isinstance(method_name, tuple):
                    names = list(methods.values())
                    approach, context = method_name
                    if method_index > 0 and names[method_index - 1][0] == approach:
                        approach = ""
                    else:
                        num_sharing = 1
                        while (
                            method_index + num_sharing < len(names)
                            and names[method_index + num_sharing][0] == approach
                        ):
                            num_sharing += 1
                        approach = f"\\multirow[t]{{{num_sharing}}}{{*}}{{{approach}}}"
                    name_cells = [approach, context]
                else:
                    name_cells = [method_name]
                row_cells = [model_cell, *name_cells, *cells]
                # A gray line is coloured cell by cell from the target model on, not by
                # \rowcolor, so the group label, set in the group's first line, is never
                # painted over by a later line's colour
                if method in highlighted:
                    row_cells = [f"\\cellcolor{{gray!12}}{cell}" for cell in row_cells]
                lines.append(f"{group_cell} & {' & '.join(row_cells)} {end}")
        lines.append("\\midrule" if group_index < len(groups) - 1 else "\\bottomrule")
    lines.append("\\end{tabular}")

    return "\n".join(lines)


def main(args: argparse.Namespace) -> None:
    """Print the LaTeX table of the tagging results.

    Parameters
    ----------
    args: argparse.Namespace
        Run arguments.

    Returns
    -------
    None
    """
    suffix = run_suffix(temperature=args.temperature, num_samples=args.num_samples)
    run_name = f"test{suffix}"
    # What the tables, figures, examples and caches are named after: the run, and the
    # summary style when it is not the default one
    file_suffix = suffix + (
        ""
        if args.summary_style == defaults.u_tagging.SUMMARY_STYLE
        else f"_{args.summary_style}"
    )
    results_dir = os.path.join(args.output_dir, "main_results")
    for directory in ("tables", "figures", "examples", "bootstrap_cache"):
        os.makedirs(os.path.join(results_dir, directory), exist_ok=True)
    items_dir = os.path.join(args.output_dir, "items")
    models = args.models or sorted(
        {
            model
            for dataset in DATASETS
            if os.path.isdir(os.path.join(items_dir, dataset))
            for model in os.listdir(os.path.join(items_dir, dataset))
            if os.path.isdir(os.path.join(items_dir, dataset, model))
            and not model.startswith(".")
        }
    )
    # The LaTeX of every table, by the name of its file, in the order printed
    tables = {}
    # By dataset, the scores of every line
    scores = {
        dataset: score_dataset(
            dataset_dir=os.path.join(items_dir, dataset),
            cache_dir=os.path.join(results_dir, "bootstrap_cache", dataset),
            models=models,
            run_name=run_name,
            summary_style=args.summary_style,
            num_bootstrap_samples=args.num_bootstrap_samples,
            seed=args.seed,
            num_examples=args.num_examples,
            cache_name=f"main{file_suffix}",
        )
        for dataset in DATASETS
    }
    tables["main"] = (
        "% Main results: per dataset, the word-level F1 of the tags and their graded "
        "appropriateness, one line per approach and target model, on the items no "
        "line rewrote\n"
        + format_table(
            scores=scores,
            models=models,
            decimals=args.decimals,
            num_bootstrap_samples=args.num_bootstrap_samples,
            drop_rewritten=True,
            show_rewritten=True,
        )
    )
    # The same table on every item, those whose candidate response a line rewrote
    # included
    tables["main_every_item"] = (
        "% Main results on every item, those whose candidate response a line "
        "rewrote included\n"
        + format_table(
            scores={
                dataset: score_dataset(
                    dataset_dir=os.path.join(items_dir, dataset),
                    cache_dir=os.path.join(results_dir, "bootstrap_cache", dataset),
                    models=models,
                    run_name=run_name,
                    summary_style=args.summary_style,
                    num_bootstrap_samples=args.num_bootstrap_samples,
                    seed=args.seed,
                    num_examples=args.num_examples,
                    drop_rewritten=False,
                    cache_name=f"main_every_item{file_suffix}",
                )
                for dataset in DATASETS
            },
            models=models,
            decimals=args.decimals,
            num_bootstrap_samples=args.num_bootstrap_samples,
            drop_rewritten=False,
        )
    )

    # The amortized student trained on every dataset at once against the one trained
    # on each dataset alone, in a table of its own after the other two, so that the
    # main table stays without it. The direct baseline is scored as well, as the cost
    # of every line counts from its replies, but not shown. Each dataset is scored on
    # the items the main table kept, so that the student trained on it alone scores as
    # it does there
    joint_scores = {
        dataset: score_dataset(
            dataset_dir=os.path.join(items_dir, dataset),
            cache_dir=os.path.join(results_dir, "bootstrap_cache", dataset),
            models=models,
            run_name=run_name,
            summary_style=args.summary_style,
            num_bootstrap_samples=args.num_bootstrap_samples,
            seed=args.seed,
            num_examples=args.num_examples,
            methods={"direct": METHODS["direct"], **AMORTIZATION_METHODS},
            cache_name=f"amortization{file_suffix}",
            optional_methods=set(),
            items=(
                next(iter(scores[dataset].values()))["prompts"]
                if scores[dataset]
                else None
            ),
        )
        for dataset in DATASETS
    }
    if any(joint_scores.values()):
        tables["amortization"] = (
            "% Amortization: the student trained on each dataset alone against the "
            "one trained on all datasets at once, on the items of the main results\n"
            + format_table(
                scores=joint_scores,
                models=models,
                decimals=args.decimals,
                num_bootstrap_samples=args.num_bootstrap_samples,
                drop_rewritten=True,
                methods=AMORTIZATION_METHODS,
                rotate_groups=True,
            )
        )
    else:
        print(
            "No target model has both amortized results on any dataset, so no "
            "amortization table (joint) is printed",
            file=sys.stderr,
        )

    # The tagging context ablation, in a table of its own: free-form and choice
    # u-tagging from the samples, the unique claims and the summary. The direct
    # baseline is scored as well, as the cost of every line counts from its replies,
    # but not shown. Each dataset is scored on the items the main table kept, so that
    # the summary lines score as they do there
    context_scores = {
        dataset: score_dataset(
            dataset_dir=os.path.join(items_dir, dataset),
            cache_dir=os.path.join(results_dir, "bootstrap_cache", dataset),
            models=models,
            run_name=run_name,
            summary_style=args.summary_style,
            num_bootstrap_samples=args.num_bootstrap_samples,
            seed=args.seed,
            num_examples=args.num_examples,
            methods={"direct": METHODS["direct"], **CONTEXT_METHODS},
            cache_name=f"context_ablation{file_suffix}",
            optional_methods=set(),
            items=(
                next(iter(scores[dataset].values()))["prompts"]
                if scores[dataset]
                else None
            ),
        )
        for dataset in DATASETS
    }
    if any(context_scores.values()):
        tables["context_ablation"] = (
            "% Tagging context ablation: free-form and choice u-tagging deciding "
            "from the samples, the unique claims or the belief state summary, with the "
            "tagging call's input tokens in thousands, on the items of the main "
            "results\n"
            + format_table(
                scores=context_scores,
                models=models,
                decimals=args.decimals,
                num_bootstrap_samples=args.num_bootstrap_samples,
                drop_rewritten=True,
                methods=CONTEXT_METHODS,
                highlighted=frozenset({"u_tagging", "u_choice"}),
                show_input_tokens=True,
            )
        )
    else:
        print(
            "No target model has results for every tagging context on any dataset, "
            "so no tagging context table is printed",
            file=sys.stderr,
        )
    print("\n\n".join(tables.values()))
    for name, table in tables.items():
        path = os.path.join(results_dir, "tables", f"{name}{file_suffix}.tex")
        with open(path, "w") as file:
            file.write(table + "\n")
        print(f"Table {name} saved to {path}", file=sys.stderr)

    path = os.path.join(results_dir, "figures", f"tag_usage{file_suffix}.pdf")
    plot_tag_usage(scores=scores, models=models, path=path)
    print(f"Tag usage overview saved to {path}", file=sys.stderr)
    for name, metric in (
        ("f1", "word_f1_tags"),
        ("appropriateness", "appropriateness_graded_tags"),
    ):
        path = os.path.join(results_dir, "figures", f"cost_vs_{name}{file_suffix}.pdf")
        plot_cost_scatter(
            scores=scores,
            models=models,
            metric=metric,
            metric_name=METRICS[metric],
            path=path,
        )
        print(f"Cost scatter of {METRICS[metric]} saved to {path}", file=sys.stderr)

    for dataset, lines in scores.items():
        for model in dict.fromkeys(model for model, _ in lines):
            path = os.path.join(
                results_dir, "examples", f"{dataset}_{model}{file_suffix}.md"
            )
            write_examples(
                examples_per_method={
                    method: lines[model, method]["examples"]
                    for method in METHODS
                    if (model, method) in lines
                },
                dataset=dataset,
                model=model,
                path=path,
            )
            print(f"Examples of {dataset}, {model} saved to {path}", file=sys.stderr)

    # Last, the items dropped because a line rewrote their candidate response
    rewritten = []
    for dataset, lines in scores.items():
        if not lines:
            continue
        score = next(iter(lines.values()))
        num_rewritten = len({offender["prompt"] for offender in score["rewritten"]})
        print(
            f"{dataset}: dropped {num_rewritten} of {score['num_common_items']} items "
            f"({num_rewritten / score['num_common_items']:.1%}) from every approach, "
            "as a tagged response rewrote their candidate response",
            file=sys.stderr,
        )
        rewritten += [
            {"dataset": dataset} | offender for offender in score["rewritten"]
        ]
    path = os.path.join(results_dir, f"rewritten_items{file_suffix}.jsonl")
    write_jsonl(path=path, rows=rewritten, mode="w")
    print(f"{len(rewritten)} rewriting response(s) saved to {path}", file=sys.stderr)


def parse_args() -> argparse.Namespace:
    """Parse the command line.

    Returns
    -------
    argparse.Namespace
        Parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description="Present the results of run_tagging_experiments.py."
    )
    parser.add_argument(
        "--models",
        type=str,
        nargs="+",
        default=None,
        help="Target models, as their results directories are named, one block of "
        "lines each, in the order given. None shows every model with results on "
        "any dataset of the table.",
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
        default=defaults.u_tagging.SUMMARY_STYLE,
        help="Summary style of the u-tagging results to show.",
    )
    parser.add_argument(
        "--decimals", type=int, default=2, help="Decimals of every number shown."
    )
    parser.add_argument(
        "--num-bootstrap-samples",
        type=int,
        default=defaults.u_tagging.PRESENTATION_NUM_BOOTSTRAP_SAMPLES,
        help="Draws of the items, with replacement, behind the standard deviations "
        "and the significance tests.",
    )
    parser.add_argument("--seed", type=int, default=defaults.u_tagging.SEED)
    parser.add_argument(
        "--num-examples",
        type=int,
        default=defaults.u_tagging.PRESENTATION_NUM_EXAMPLES,
        help="Items per dataset whose tagged responses are written out as examples, "
        "every approach's next to the silver tags, in plain text and as LaTeX.",
    )

    return parser.parse_args()


if __name__ == "__main__":
    main(args=parse_args())
