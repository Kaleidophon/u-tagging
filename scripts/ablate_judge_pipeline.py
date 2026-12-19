"""
Ablations over the judge pipeline of the u-tagging experiments (run_tagging_experiments.py).

The silver tags of the tagging experiments rest on the support of each silver claim of the
candidate response: the share of the judge samples that support it. This script asks how
many judge samples that support needs, using only the stored results, so it makes no API
calls.

The silver claims are read from <items_dir>/<dataset>/<model>/<run_name>/scored/direct.jsonl,
the scored results of the direct baseline, which hold one record per test item with the
silver claims its candidate response was scored against. silver_tags.jsonl is not
read: it is an append-only cache that also keeps rows made from earlier candidate
responses and judge samples.

For every silver claim and every k from
--min-samples to the number of judge samples, the first k judge samples, in their stored
order, give

1. support MSE: the support from the first k samples is the share of samples 0..k-1
   among the claim's supporting_samples, and its squared error to the support from all
   judge samples is averaged over every claim of the dataset and model. The error is 0
   at the last k by construction, since that support is the reference.
2. coverage: the percentage of claims that at least one of the first k samples
   supports.

Each metric gets one figure per dataset, <output_dir>/<name>_<dataset>.pdf with name
judge_support_mse or judge_claim_coverage, one line per model with a band of one
standard error over claims, and one with every dataset, <output_dir>/<name>.pdf, one
line per dataset, the mean over its models. The per-k values go to
<output_dir>/judge_ablation.json.

For a human validation of Jev's support decisions, every dataset and model also gives
--num-validation-pairs pairs of a silver claim and one judge sample, half of them pairs
where Jev found the sample to support the claim and half where it did not, drawn at
random with --seed and from as many different items as there are pairs. They go to
<validation_dir>/pairs.jsonl, with Jev's decision, and, shuffled and without it, to
<validation_dir>/annotation.csv for the annotators, whose "human_supported" column is
left empty. Both are written only when pairs.jsonl does not exist yet, so a rerun never
overwrites annotations; annotate_jev_support.py fills that column.

Once annotation.csv holds judgements, the agreement of Jev's decisions with them is
measured, over all pairs and per dataset and per model: Cohen's kappa with a bootstrap
95% interval, raw agreement, the confusion matrix, and Jev's precision and recall for
"supported", taking the human judgements as the truth. Pairs judged undecided are left
out and counted. The results go to <validation_dir>/agreement.json, their table to
<validation_dir>/agreement.md, and a booktabs table of Cohen's kappa for the paper to
<validation_dir>/agreement.tex.
"""

# STD
import argparse
import csv
import json
import os
import random

# EXT
import matplotlib

# Chosen before pyplot is imported: the script only ever writes files, and a remote box
# has no display for the interactive backends to find
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import cohen_kappa_score

# PROJECT
import src.defaults as defaults
from src.tagging.evaluation import (
    get_candidate_response,
)
from src.jsonl import read_jsonl, write_jsonl
from src.tagging.results import (
    DATASETS,
    LABEL_FONT_SIZE,
    LEGEND_FONT_SIZE,
    MODEL_NAMES,
    TICK_FONT_SIZE,
)

# Target models the ablations run over
MODELS = (
    "claude-haiku-5-5",
    "gpt-5.4-mini",
    "Qwen_Qwen3.5-9B",
    "mistralai_Ministral-3-8B-Reasoning-2512",
)
MARKER_SIZE = 7
# Support difference drawn as a reference line: an MSE of its square is a root mean
# squared difference of this much to the support from all judge samples
SUPPORT_DIFFERENCE = 0.05


def support_metrics(
    records: list[dict], num_judge_samples: int, min_samples: int
) -> dict[str, np.ndarray]:
    """Per silver claim, its support error and coverage from the first k judge samples.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl, each with its silver_claims and their
        supporting_samples, the indices of the judge samples supporting the claim.
    num_judge_samples: int
        Number of judge samples per record, the support of all of them being the reference.
    min_samples: int
        Smallest number of judge samples k evaluated.

    Returns
    -------
    dict[str, np.ndarray]
        Arrays of shape (num_claims, num_judge_samples - min_samples + 1), one row per
        claim and one column per k from min_samples upward: "mse" holds the squared error
        of the support from the first k samples to the support from all of them, and
        "coverage" 100 where at least one of the first k samples supports the claim and
        0 otherwise.
    """
    claims = [claim for record in records for claim in record["silver_claims"]]
    votes = np.zeros((len(claims), num_judge_samples))
    for row, claim in enumerate(claims):
        votes[row, claim["supporting_samples"]] = 1

    num_samples = np.arange(1, num_judge_samples + 1)
    num_supporting = np.cumsum(votes, axis=1)
    supports = num_supporting / num_samples

    return {
        "mse": ((supports - supports[:, -1:]) ** 2)[:, min_samples - 1 :],
        "coverage": 100.0 * (num_supporting > 0)[:, min_samples - 1 :],
    }


def sample_validation_pairs(
    records: list[dict], dataset: str, model: str, num_pairs: int, rng: random.Random
) -> list[dict]:
    """Draw pairs of a silver claim and a judge sample, half supported by Jev and half not.

    Every (claim, judge sample) pair of the records is supported when the sample's index
    is among the claim's supporting_samples. Each half is drawn at random from its pairs,
    taking at most one pair per item until every item has given one, so that the pairs
    spread over as many items as possible.

    Parameters
    ----------
    records: list[dict]
        Records of scored/direct.jsonl, each with its "prompt", "candidate_response" (the
        candidate response), "judge_samples" and "silver_claims".
    dataset: str
        Name of the dataset, stored with every pair.
    model: str
        Target model, stored with every pair.
    num_pairs: int
        Number of pairs drawn; half of them supported, rounded down, the rest not.
    rng: random.Random
        Random number generator drawing the pairs.

    Returns
    -------
    list[dict]
        The pairs, supported ones first, each with its "id", "dataset", "model",
        "query", "candidate_response", "claim", "quote", "judge_sample_index",
        "judge_sample" text and "jev_supported".
    """
    pairs = {True: [], False: []}
    for item_index, record in enumerate(records):
        for claim in record["silver_claims"]:
            supporting = set(claim["supporting_samples"])
            for sample in record["judge_samples"]:
                pairs[sample["index"] in supporting].append((item_index, claim, sample))

    drawn = []
    for jev_supported, num_drawn in (
        (True, num_pairs // 2),
        (False, num_pairs - num_pairs // 2),
    ):
        candidates = pairs[jev_supported]
        rng.shuffle(candidates)
        # First the first pair of every item, then the rest, so that items repeat only
        # once every item has given a pair
        seen = set()
        firsts, rest = [], []
        for candidate in candidates:
            (rest if candidate[0] in seen else firsts).append(candidate)
            seen.add(candidate[0])
        if len(candidates) < num_drawn:
            print(
                f"{dataset} / {model}: only {len(candidates)} pair(s) with "
                f"jev_supported={jev_supported}, fewer than {num_drawn}."
            )
        for item_index, claim, sample in (firsts + rest)[:num_drawn]:
            record = records[item_index]
            drawn.append(
                {
                    "id": f"{dataset}-{model}-{item_index}-{len(drawn)}",
                    "dataset": dataset,
                    "model": model,
                    "query": record["prompt"],
                    "candidate_response": get_candidate_response(record=record),
                    "claim": claim["text"],
                    "quote": claim["quote"],
                    "judge_sample_index": sample["index"],
                    "judge_sample": sample["text"],
                    "jev_supported": jev_supported,
                }
            )

    return drawn


DATASET_MARKERS = {"simpleqa": "o", "ambig_qa": "s", "eli5": "^", "longfact": "D"}
# Per metric of support_metrics(): the name its figures are written under, its y label,
# and the y value of a dashed reference line, or None for none
METRICS = {
    "mse": ("judge_support_mse", "Claim Support MSE", SUPPORT_DIFFERENCE**2),
    "coverage": ("judge_claim_coverage", "Claims covered (%)", None),
}


def style_axes(
    axes, num_samples: np.ndarray, xlabel: str, ylabel: str, reference: float | None
) -> None:
    """Label and style axes holding a metric against a number of samples.

    Parameters
    ----------
    axes: matplotlib.axes.Axes
        Axes to style.
    num_samples: np.ndarray
        Numbers of samples k evaluated, each getting a tick; the smallest and every
        multiple of 5 also get a label.
    xlabel: str
        Label of the x-axis.
    ylabel: str
        Label of the y-axis.
    reference: float | None
        y value of a dashed reference line, or None for none. For the support MSE it is
        SUPPORT_DIFFERENCE squared, where the support from k judge samples is off from the
        support from all of them by SUPPORT_DIFFERENCE in root mean square.

    Returns
    -------
    None
    """
    axes.set_xlabel(xlabel, fontsize=LABEL_FONT_SIZE, labelpad=10)
    axes.set_ylabel(ylabel, fontsize=LABEL_FONT_SIZE)
    axes.set_xticks(
        num_samples,
        labels=[
            str(k) if k == num_samples[0] or k % 5 == 0 else "" for k in num_samples
        ],
    )
    axes.tick_params(labelsize=TICK_FONT_SIZE)
    axes.grid(axis="y", alpha=0.3)
    axes.spines[["top", "right"]].set_visible(False)
    if reference is not None:
        axes.set_ylim(bottom=0)
        axes.axhline(
            reference, color="0.45", linestyle=(0, (6, 4)), linewidth=1.2, zorder=0
        )


def plot_datasets(
    summary: dict[str, dict[str, dict]],
    metric: str,
    name: str,
    ylabel: str,
    reference: float | None,
    output_dir: str,
    xlabel: str = "Num. judge samples",
) -> None:
    """Plot one metric, one figure per dataset and one with every dataset.

    Each dataset goes to <output_dir>/<name>_<dataset>.pdf, one colour per model, each
    line with a band of one standard error. Every dataset goes into one axes in
    <output_dir>/<name>.pdf, one line per dataset: the mean of its models' values, each
    model weighing the same however many claims it has, and one marker per dataset
    (DATASET_MARKERS).

    Parameters
    ----------
    summary: dict[str, dict[str, dict]]
        Per dataset, per model, its "num_samples" and per metric its mean under the
        metric's name and standard error under "<metric>_sem", as main() builds it.
    metric: str
        Metric plotted, a key of the models' results.
    name: str
        Name the figures are written under.
    ylabel: str
        Label of the y-axis.
    reference: float | None
        y value of a dashed reference line, or None for none.
    output_dir: str
        Directory the figures are written to.
    xlabel: str
        Label of the x-axis.

    Returns
    -------
    None
    """
    legend_style = {
        "loc": "upper center",
        "frameon": False,
        "fontsize": LEGEND_FONT_SIZE,
    }

    for dataset, results in summary.items():
        figure, axes = plt.subplots(figsize=(7.8, 4.8))
        for model, result in results.items():
            num_samples = np.array(result["num_samples"])
            mean, sem = np.array(result[metric]), np.array(result[f"{metric}_sem"])
            axes.plot(
                num_samples,
                mean,
                marker="o",
                markersize=MARKER_SIZE,
                label=MODEL_NAMES.get(model, model),
            )
            axes.fill_between(num_samples, mean - sem, mean + sem, alpha=0.2)
        style_axes(
            axes=axes,
            num_samples=num_samples,
            xlabel=xlabel,
            ylabel=ylabel,
            reference=reference,
        )
        axes.legend(bbox_to_anchor=(0.5, -0.25), ncol=2, **legend_style)
        path = os.path.join(output_dir, f"{name}_{dataset}.pdf")
        figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
        plt.close(figure)
        print(f"Wrote '{path}' ({len(results)} model(s)).")

    figure, axes = plt.subplots(figsize=(7.8, 4.8))
    for dataset, results in summary.items():
        num_samples = np.array(next(iter(results.values()))["num_samples"])
        model_means = np.array([result[metric] for result in results.values()])
        axes.plot(
            num_samples,
            model_means.mean(axis=0),
            marker=DATASET_MARKERS.get(dataset, "o"),
            markersize=MARKER_SIZE,
            label=DATASETS.get(dataset, dataset),
        )
    style_axes(
        axes=axes,
        num_samples=num_samples,
        xlabel=xlabel,
        ylabel=ylabel,
        reference=reference,
    )
    axes.legend(bbox_to_anchor=(0.5, -0.25), ncol=2, **legend_style)
    path = os.path.join(output_dir, f"{name}.pdf")
    figure.savefig(path, bbox_inches="tight", pad_inches=0.05)
    plt.close(figure)
    print(f"Wrote '{path}' ({len(summary)} dataset(s)).")


def measure_agreement(
    pairs: list[dict], num_bootstrap: int = 2000, seed: int = 0
) -> dict:
    """Measure the agreement of Jev's support decisions with human judgements.

    Parameters
    ----------
    pairs: list[dict]
        Pairs with a boolean "jev_supported" and a "human_supported" of "supported" or
        "not_supported"; others, undecided or unjudged, have to be left out before.
    num_bootstrap: int
        Resamples of the pairs for the 95% interval of Cohen's kappa.
    seed: int
        Seed of the resampling.

    Returns
    -------
    dict
        "num_pairs", "kappa" (Cohen's) with its "kappa_ci" (2.5th and 97.5th percentile
        over the resamples), "raw_agreement", "confusion" (counts by
        "jev_<decision>_human_<decision>"), and Jev's "precision" and "recall" for
        "supported", taking the human judgements as the truth.
    """
    jev = np.array([pair["jev_supported"] for pair in pairs], dtype=int)
    human = np.array(
        [pair["human_supported"] == "supported" for pair in pairs], dtype=int
    )
    rng = np.random.default_rng(seed)
    resampled = [
        cohen_kappa_score(jev[indices], human[indices])
        for indices in rng.integers(0, len(pairs), size=(num_bootstrap, len(pairs)))
    ]

    return {
        "num_pairs": len(pairs),
        "kappa": float(cohen_kappa_score(jev, human)),
        "kappa_ci": [
            float(value) for value in np.nanpercentile(resampled, [2.5, 97.5])
        ],
        "raw_agreement": float(np.mean(jev == human)),
        "confusion": {
            f"jev_{jev_name}_human_{human_name}": int(
                np.sum((jev == jev_value) & (human == human_value))
            )
            for jev_value, jev_name in ((1, "yes"), (0, "no"))
            for human_value, human_name in ((1, "yes"), (0, "no"))
        },
        "precision": float(human[jev == 1].mean()),
        "recall": float(jev[human == 1].mean()),
    }


def format_decimal(value: float) -> str:
    """Format a value with two decimals and without the zero before the decimal point.

    Parameters
    ----------
    value: float
        Value to format, between -1 and 1.

    Returns
    -------
    str
        The value as ".68" or "-.12", in LaTeX math for a minus sign.
    """
    text = f"{value:.2f}".replace("0.", ".", 1)
    return f"${text}$" if text.startswith("-") else text


def report_agreement(pairs_path: str, annotation_path: str) -> None:
    """Measure and report the agreement of Jev with the human judgements.

    Jev's decisions are read from the pairs, the human ones from the annotation CSV, by
    pair id. The agreement is measured over all pairs judged supported or not
    supported, and per dataset and per model; its table is printed and written to
    agreement.md, every result to agreement.json, and a booktabs table of Cohen's kappa
    with its 95% interval set small behind it, the subsets of all pairs, of datasets and of models
    separated by rules, to agreement.tex, all next to the CSV. Without any
    judgement in the CSV, nothing is measured.

    Parameters
    ----------
    pairs_path: str
        JSONL of the validation pairs, with Jev's decisions.
    annotation_path: str
        Annotation CSV holding the human judgements.

    Returns
    -------
    None
    """
    with open(annotation_path, newline="") as file:
        judgements = {row["id"]: row["human_supported"] for row in csv.DictReader(file)}
    if not any(judgements.values()):
        print(f"No judgements in '{annotation_path}' yet; skipping the agreement.")
        return
    pairs = [
        pair | {"human_supported": judgements.get(pair["id"], "")}
        for pair in read_jsonl(pairs_path)
    ]
    decided = [
        pair
        for pair in pairs
        if pair["human_supported"] in ("supported", "not_supported")
    ]

    results = {
        "num_undecided": sum(pair["human_supported"] == "undecided" for pair in pairs),
        "num_unjudged": sum(not pair["human_supported"] for pair in pairs),
        "all": measure_agreement(pairs=decided),
    }
    for key in ("dataset", "model"):
        results[key] = {
            value: measure_agreement(
                pairs=[pair for pair in decided if pair[key] == value]
            )
            for value in dict.fromkeys(pair[key] for pair in decided)
        }

    rows = (
        [("All", results["all"])]
        + [
            (DATASETS.get(dataset, dataset), result)
            for dataset, result in results["dataset"].items()
        ]
        + [
            (MODEL_NAMES.get(model, model), result)
            for model, result in results["model"].items()
        ]
    )
    confusion = results["all"]["confusion"]
    table = "\n".join(
        [
            "| Subset | n | Cohen's κ | 95% CI | Agreement | Precision | Recall |",
            "|---|---|---|---|---|---|---|",
            *(
                f"| {name} | {result['num_pairs']} | {result['kappa']:.2f} | "
                f"{result['kappa_ci'][0]:.2f}–{result['kappa_ci'][1]:.2f} | "
                f"{result['raw_agreement']:.2f} | {result['precision']:.2f} | "
                f"{result['recall']:.2f} |"
                for name, result in rows
            ),
            "",
            f"{results['num_undecided']} pair(s) judged undecided and "
            f"{results['num_unjudged']} unjudged are left out. Precision and recall are "
            'Jev\'s for "supported", taking the human judgements as the truth.',
            "",
            "| | Human: supported | Human: not supported |",
            "|---|---|---|",
            f"| Jev: supported | {confusion['jev_yes_human_yes']} | "
            f"{confusion['jev_yes_human_no']} |",
            f"| Jev: not supported | {confusion['jev_no_human_yes']} | "
            f"{confusion['jev_no_human_no']} |",
        ]
    )
    print(table)

    groups = [
        rows[:1],
        rows[1 : 1 + len(results["dataset"])],
        rows[1 + len(results["dataset"]) :],
    ]
    latex = "\n".join(
        [
            r"\begin{table}[t]",
            r"\centering",
            r"\small",
            r"\begin{tabular}{lrl}",
            r"\toprule",
            r"Subset & $n$ & Cohen's $\kappa$ {\scriptsize (95\% CI)} \\",
            *(
                line
                for group in groups
                for line in [
                    r"\midrule",
                    *(
                        f"{name} & {result['num_pairs']} & "
                        f"{format_decimal(value=result['kappa'])} "
                        r"{\scriptsize "
                        f"[{format_decimal(value=result['kappa_ci'][0])}, "
                        f"{format_decimal(value=result['kappa_ci'][1])}]}} \\\\"
                        for name, result in group
                    ),
                ]
            ),
            r"\bottomrule",
            r"\end{tabular}",
            r"\caption{Agreement of Jev's support decisions with human judgements of "
            r"whether a judge sample supports a claim, with bootstrap 95\% confidence "
            r"intervals.}",
            r"\label{tab:jev-agreement}",
            r"\end{table}",
        ]
    )

    directory = os.path.dirname(annotation_path)
    with open(os.path.join(directory, "agreement.tex"), "w") as file:
        file.write(latex + "\n")
    with open(os.path.join(directory, "agreement.json"), "w") as file:
        json.dump(results, file, indent=2)
    with open(os.path.join(directory, "agreement.md"), "w") as file:
        file.write(table + "\n")
    print(
        f"Wrote 'agreement.json', 'agreement.md' and 'agreement.tex' to '{directory}'."
    )


def main(args: argparse.Namespace) -> None:
    """Compute the support errors and coverage for every dataset and model, and plot them.

    Parameters
    ----------
    args: argparse.Namespace
        Arguments from parse_args().

    Returns
    -------
    None
    """
    os.makedirs(args.output_dir, exist_ok=True)
    summary = {}
    validation_pairs = []
    rng = random.Random(args.seed)

    for dataset in args.datasets:
        results = {}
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

            records = read_jsonl(path)
            validation_pairs.extend(
                sample_validation_pairs(
                    records=records,
                    dataset=dataset,
                    model=model,
                    num_pairs=args.num_validation_pairs,
                    rng=rng,
                )
            )
            metrics = support_metrics(
                records=records,
                num_judge_samples=args.num_judge_samples,
                min_samples=args.min_samples,
            )
            num_claims = len(metrics["mse"])
            results[model] = {
                "num_samples": list(
                    range(args.min_samples, args.num_judge_samples + 1)
                ),
                "num_claims": num_claims,
            }
            for metric, values in metrics.items():
                results[model][metric] = values.mean(axis=0).tolist()
                results[model][f"{metric}_sem"] = (
                    values.std(axis=0, ddof=1) / np.sqrt(num_claims)
                ).tolist()
            print(
                f"{dataset} / {model}: {num_claims} claims, MSE / coverage (%) at k = "
                + ", ".join(
                    f"{k}: {mse:.4f} / {coverage:.1f}"
                    for k, mse, coverage in zip(
                        results[model]["num_samples"],
                        results[model]["mse"],
                        results[model]["coverage"],
                    )
                )
            )

        if results:
            summary[dataset] = results

    for metric in METRICS:
        name, ylabel, reference = METRICS[metric]
        plot_datasets(
            summary=summary,
            metric=metric,
            name=name,
            ylabel=ylabel,
            reference=reference,
            output_dir=args.output_dir,
        )

    summary_path = os.path.join(args.output_dir, "judge_ablation.json")
    with open(summary_path, "w") as file:
        json.dump(summary, file, indent=2)
    print(f"Wrote '{summary_path}'.")

    pairs_path = os.path.join(args.validation_dir, "pairs.jsonl")
    annotation_path = os.path.join(args.validation_dir, "annotation.csv")
    if os.path.exists(pairs_path):
        print(f"Keeping the validation pairs in '{pairs_path}', which already exists.")
    else:
        os.makedirs(args.validation_dir, exist_ok=True)
        write_jsonl(path=pairs_path, rows=validation_pairs)
        shuffled = rng.sample(validation_pairs, k=len(validation_pairs))
        fields = ["id", "query", "claim", "judge_sample", "human_supported"]
        with open(annotation_path, "w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            for pair in shuffled:
                writer.writerow({field: pair.get(field, "") for field in fields})
        print(
            f"Wrote {len(validation_pairs)} validation pair(s) to '{pairs_path}' and, "
            f"shuffled and without Jev's decisions, to '{annotation_path}'."
        )

    report_agreement(pairs_path=pairs_path, annotation_path=annotation_path)


def parse_args() -> argparse.Namespace:
    """Parse the command line arguments.

    Returns
    -------
    argparse.Namespace
        The parsed arguments.
    """
    parser = argparse.ArgumentParser(
        description="Ablate the number of judge samples behind the silver tags."
    )
    parser.add_argument("--items-dir", type=str, default="results/items")
    parser.add_argument(
        "--run-name", type=str, default="test"
    )
    parser.add_argument("--datasets", nargs="+", default=list(DATASETS))
    parser.add_argument("--models", nargs="+", default=list(MODELS))
    parser.add_argument("--num-judge-samples", type=int, default=20)
    parser.add_argument("--min-samples", type=int, default=3)
    parser.add_argument(
        "--output-dir", type=str, default="results/ablations/judge"
    )
    parser.add_argument(
        "--validation-dir",
        type=str,
        default="results/ablations/judge/human_validation",
    )
    parser.add_argument("--num-validation-pairs", type=int, default=20)
    parser.add_argument("--seed", type=int, default=defaults.u_tagging.SEED)

    return parser.parse_args()


if __name__ == "__main__":
    main(args=parse_args())
