"""
The library behind the u-tagging study's mixture of items: reading a mixture config,
sampling items from its sources, building and writing the belief states of those items,
filtering them once measured, weighting their claims to meet target marginals, and the
judge's cached replies to the prompts the study sends it (cached_judge_replies()).

create_u_tagging_study_data.py builds the u-tagging study's items with it.
"""

# STD
import argparse
from collections import Counter, defaultdict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import inspect
from itertools import batched
import json
import os
import random
import sys

# EXT
from ipfn import ipfn
import numpy as np
from tqdm import tqdm
import yaml

# PROJECT
from .belief_state.aggregation import aggregate, summarize_belief_states
from .belief_state.base import BeliefState
from .belief_state.answers import belief_state_record
from .canaries import (
    check_belief_states,
    report_canaries,
    report_sample_block,
)
from .client import get_client
from .data import REGISTRY
from .data.base import DatasetItem
from . import defaults
from .jsonl import fingerprint, read_cache, write_jsonl
from .sampling import get_samples
from .api_keys import import_secrets
from .run_log import log_and_print


# GLOBAL
# Keys that load_from_file() re-derives from an item's top-level fields; they must
# not be duplicated inside the nested "metadata" (the ** merge there would win).
_PROMOTED_KEYS = ("dataset", "task_type", "id")


def load_config(path: str) -> dict:
    """Parse and lightly validate the mixture config (YAML or JSON).

    Parameters
    ----------
    path: str
        YAML or JSON mixture config.

    Returns
    -------
    dict
        The parsed config.
    """
    with open(path) as f:
        config = yaml.safe_load(f)

    if not isinstance(config, dict) or "sources" not in config:
        raise ValueError(f"Config '{path}' must be a mapping with a 'sources' list.")

    sources = config["sources"]
    if not isinstance(sources, list) or not sources:
        raise ValueError(f"Config '{path}': 'sources' must be a non-empty list.")

    for i, source in enumerate(sources):
        if not isinstance(source, dict):
            raise ValueError(f"Config '{path}': source #{i} must be a mapping.")
        missing = [k for k in ("dataset", "split", "n") if k not in source]
        if missing:
            raise ValueError(
                f"Config '{path}': source #{i} is missing field(s): {', '.join(missing)}."
            )

    return config


def item_to_row(item: DatasetItem, dataset_id: str, task_type: str) -> dict:
    """Convert a DatasetItem into an items-file row understood by load_from_file().

    Parameters
    ----------
    item: DatasetItem
        Item to convert.
    dataset_id: str
        Dataset the item came from.
    task_type: str
        Task type its adapter reports.

    Returns
    -------
    dict
        One line of an items file.
    """
    row = {
        "query": item.query,
        "gold": item.gold,
        "dataset": dataset_id,
        "task_type": task_type,
    }

    item_id = item.metadata.get("id")
    if item_id is not None:
        row["id"] = item_id

    # Preserve any remaining provenance (e.g. split, subject) without clobbering the
    # promoted keys, which load_from_file re-derives from the top-level fields.
    extra = {k: v for k, v in item.metadata.items() if k not in _PROMOTED_KEYS}
    if extra:
        row["metadata"] = extra

    return row


def sample_source(source: dict, rng: random.Random) -> list[dict]:
    """Load one (dataset, split[, subset]), randomly sample n items, return rows.

    Draws are cached in ``defaults.shared.MIXTURE_CACHE_DIR/source_samples.jsonl`` by the
    source, the state of the generator before the draw and the source code of the
    adapter's module, together with the state after it. A cached draw skips loading
    the dataset and moves the generator on as the draw did, so the sources after it
    draw what they would have.

    Parameters
    ----------
    source: dict
        One config entry, naming a dataset, a split, an optional subset and how many
        items to draw.
    rng: random.Random
        Generator the sample is drawn with, left in the state the draw leaves it in.

    Returns
    -------
    list[dict]
        The sampled items as item-file rows.
    """
    dataset_id = source["dataset"]
    split = source["split"]
    subset = source.get("subset")
    n = source["n"]

    if dataset_id not in REGISTRY:
        raise ValueError(
            f"Unknown dataset '{dataset_id}'. Registered datasets: {sorted(REGISTRY)}."
        )

    adapter = REGISTRY[dataset_id]()
    # subset selects a HuggingFace config (e.g. an MMLU subject); only pass it through
    # when specified so adapters for datasets without configs stay simple.
    load_kwargs = {"split": split}
    if subset is not None:
        load_kwargs["subset"] = subset

    where = f"'{dataset_id}' split '{split}'" + (
        f" subset '{subset}'" if subset else ""
    )
    log_and_print(f"Loading {where}...")

    cache_path = os.path.join(defaults.shared.MIXTURE_CACHE_DIR, "source_samples.jsonl")
    key = fingerprint(
        json.dumps(source, sort_keys=True),
        repr(rng.getstate()),
        inspect.getsource(sys.modules[type(adapter).__module__]),
    )
    cached = read_cache(path=cache_path, key=lambda entry: entry["key"]).get(key)
    if cached is not None:
        version, internal_state, gauss_next = cached["rng_state"]
        rng.setstate((version, tuple(internal_state), gauss_next))
        log_and_print(
            f"  Sampled {len(cached['rows'])} of {cached['num_items']} items (cached)."
        )
        return cached["rows"]

    # The adapter loads (and converts) the full split; we then sample from it. This
    # keeps the mixture adapter-agnostic — no dataset-specific shuffling logic here.
    try:
        items = adapter.load(**load_kwargs)
    except TypeError as e:
        if subset is not None and "subset" in str(e):
            raise ValueError(
                f"Dataset '{dataset_id}' does not support a 'subset' (it has no "
                f"HuggingFace configs). Remove 'subset' from that source."
            ) from e
        raise

    if n > len(items):
        log_and_print(
            f"  Requested {n} but split has only {len(items)}; using all of them."
        )
        n = len(items)

    sampled = rng.sample(items, n)
    log_and_print(f"  Sampled {n} of {len(items)} items.")

    rows = [
        item_to_row(item=item, dataset_id=dataset_id, task_type=adapter.task_type)
        for item in sampled
    ]
    write_jsonl(
        path=cache_path,
        rows=[
            {
                "key": key,
                "source": source,
                "num_items": len(items),
                "rng_state": rng.getstate(),
                "rows": rows,
            }
        ],
        mode="a",
    )

    return rows


def perform_post_hoc_filtering(
    records: list[dict],
    filters: dict[str, Callable[[dict], bool]],
    describe: Callable[[dict], str],
) -> tuple[list[dict], list[dict]]:
    """Drop the records any filter rejects, once they have been measured.

    Filtering happens here rather than on the items, because what these filters ask
    about — how long a summary came out, how much it says — is only known once the
    summary exists and has been described. A record has to pass every filter to survive.

    Parameters
    ----------
    records: list[dict]
        Belief state records to filter, already carrying whatever the filters read.
    filters: dict[str, Callable[[dict], bool]]
        Per filter, a name for the log and a predicate that returns True for a record
        worth keeping, in the order they are applied.
    describe: Callable[[dict], str]
        What a rejected record carries as its "filter_reason", from the record: the
        measurements the filters read.

    Returns
    -------
    tuple[list[dict], list[dict]]
        The records every filter accepted, and those one rejected, each in the order
        given. A rejected record carries the "filter" that rejected it first, so it
        is counted once, and its "filter_reason".
    """
    kept, dropped = [], []
    for record in records:
        rejected_by = next(
            (name for name, predicate in filters.items() if not predicate(record)),
            None,
        )
        if rejected_by is None:
            kept.append(record)
            continue
        record["filter"] = rejected_by
        record["filter_reason"] = describe(record)
        dropped.append(record)

    dropped_per_filter = {
        name: sum(record["filter"] == name for record in dropped) for name in filters
    }

    log_and_print(
        f"\nPost-hoc filtering: kept {len(kept)} of {len(records)} belief state(s)."
    )
    for name, count in dropped_per_filter.items():
        log_and_print(f"  {name}: dropped {count}")

    return kept, dropped


def add_record_ids(records: list[dict]) -> list[dict]:
    """Give every record a unique id, the same one on every run.

    Each record gains a "record_id": a short hash of what makes it the cell it is — the
    query it answers, and the model and style that answered it. Ratings are collected
    on the annotator blocks, which overlap and are shuffled, so the id is what carries
    a rating back to the row it was given for, and hashing rather than numbering means
    a re-run, a reordered mixture or a partly reused one leaves the ids alone.

    A mixture that happens to hold the same cell twice would hash both rows to one id;
    the repeat is numbered into the hash so that every row still keeps an id of its own.

    Parameters
    ----------
    records: list[dict]
        Belief state records to identify.

    Returns
    -------
    list[dict]
        The same records in the same order, each with a "record_id" key.
    """
    taken = set()
    for record in records:
        fields = [
            record["query"],
            record["model_identifier"],
            record["summary_style"],
        ]
        repeat = 0
        record_id = hashlib.sha256("|".join(fields).encode()).hexdigest()[:16]
        while record_id in taken:
            repeat += 1
            record_id = hashlib.sha256(
                "|".join(fields + [str(repeat)]).encode()
            ).hexdigest()[:16]

        taken.add(record_id)
        record["record_id"] = record_id

    return records


def write_belief_state_rows(rows: list[dict], output_dir: str, config_stem: str) -> str:
    """Write every scored belief state to one JSONL beside the mixture, in its order.

    The enriched counterpart of the mixture file: one row per item, carrying the summary
    that was produced for it, the model, provider and style behind it, and its metric
    values. This is the whole dataset the annotator blocks are cut from, so it is kept
    whole as well: the blocks overlap and are shuffled, which makes them a poor place
    to read the dataset back from.

    Written in the mixture's own order, so it lines up row for row with the mixture
    file.

    Parameters
    ----------
    rows: list[dict]
        Scored belief states, in mixture order.
    output_dir: str
        Directory the mixture itself lives in.
    config_stem: str
        Config name, which names the file.

    Returns
    -------
    str
        Path written.
    """
    path = os.path.join(output_dir, f"{config_stem}_belief_states.jsonl")
    write_jsonl(path=path, rows=rows)

    log_and_print(f"\nWrote {len(rows)} scored belief state(s) to '{path}'.")

    return path


def claim_cell_counts(
    claims: list[dict], variables: tuple[str, ...]
) -> tuple[list[list], tuple[np.ndarray, ...], np.ndarray]:
    """Count the claims in every cell of the table over some of their variables.

    Parameters
    ----------
    claims: list[dict]
        Claims, each with a value for every variable.
    variables: tuple[str, ...]
        Keys of the claims spanning the table, one axis each.

    Returns
    -------
    tuple[list[list], tuple[np.ndarray, ...], np.ndarray]
        Per variable, the values that occur, sorted; per variable, every claim's
        position among them, which index the table; and the table of claim counts.
    """
    levels = [sorted({claim[variable] for claim in claims}) for variable in variables]
    cells = tuple(
        np.array([level.index(claim[variable]) for claim in claims])
        for variable, level in zip(variables, levels)
    )
    counts = np.zeros([len(level) for level in levels])
    np.add.at(counts, cells, 1)
    return levels, cells, counts


def ipfn_claim_weights(
    counts: np.ndarray,
    cells: tuple[np.ndarray, ...],
    aggregates: list[np.ndarray],
    dimensions: list[list[int]],
    label: str,
) -> np.ndarray:
    """Weigh every claim so that drawing by weight meets target sums of the table.

    Iterative proportional fitting (ipfn) adjusts the table of claim counts until its
    sums over every set of dimensions match their targets, keeping the associations
    the targets leave free. A claim's weight is its cell's fitted count over the
    claims in the cell, so that drawing by weight gives every cell its fitted count in
    expectation; a cell without claims gets none, whatever its target.

    Parameters
    ----------
    counts: np.ndarray
        Table of claim counts, as claim_cell_counts() gives it.
    cells: tuple[np.ndarray, ...]
        Per axis, every claim's index into the table.
    aggregates: list[np.ndarray]
        Target sums, one per entry of dimensions.
    dimensions: list[list[int]]
        Per target, the axes it keeps; all of them fixes the whole table.
    label: str
        Name for the warning when the targets cannot all be met at once.

    Returns
    -------
    np.ndarray
        One weight per claim, in the order of cells.
    """
    fitted, converged = ipfn.ipfn(
        counts.copy(),
        aggregates,
        dimensions,
        convergence_rate=1e-8,
        max_iteration=1000,
        verbose=1,
    ).iteration()
    if not converged:
        log_and_print(
            f"  {label}: iterative proportional fitting did not converge; its "
            "targets cannot all be met at once."
        )
    with np.errstate(divide="ignore", invalid="ignore"):
        per_claim = np.where(counts > 0, fitted / counts, 0.0)
    return per_claim[cells]


@dataclass
class ItemPlan:
    """One item on its way through the belief state stage.

    Everything an item picks up — the model that answered it, the style it will be
    summarized in, its samples, its belief state — hangs off the item itself, so the
    phases can regroup it freely without any parallel list to keep in step.
    """

    item: DatasetItem
    provider: str
    model: str
    style: str
    samples: list | None = None
    belief_state: BeliefState | None = None
    record: dict | None = None


def candidate_length_filter(
    candidate: str, min_characters: int, max_characters: int | None
) -> str | None:
    """The filter a candidate response fails for its length, if any.

    Parameters
    ----------
    candidate: str
        The candidate response, whose length is counted without its leading and
        trailing whitespace.
    min_characters: int
        Fewest characters a candidate response may have.
    max_characters: int | None
        Most characters a candidate response may have; None for no bound.

    Returns
    -------
    str | None
        The name of the filter it fails, as "candidate < 3 character(s)", or None when
        it passes.
    """
    num_characters = len(candidate.strip())
    if num_characters < min_characters:
        return f"candidate < {min_characters} character(s)"
    if max_characters is not None and num_characters > max_characters:
        return f"candidate > {max_characters} character(s)"

    return None


def generate_belief_states(
    items: list[DatasetItem],
    args: argparse.Namespace,
    config_stem: str,
    answers_dir: str,
    samples_dir: str,
    seed: int,
    min_candidate_characters: int = 0,
    max_candidate_characters: int | None = None,
) -> tuple[list[dict], list[dict]]:
    """Sample a model per item, aggregate its samples, and summarize the belief state.

    Every item draws one (provider, model) combo and one summary style at random, so a
    mixture can span several models and presentations at once and the ratings collected
    on it can be compared across them.

    The run goes a phase at a time rather than a model at a time: all sampling first
    (one pass per model, since a sample belongs to one model), then one aggregation over
    every item, then one summarization pass in which each item is given the style it
    drew. The last two go to the judge, so batching them across the whole mixture keeps
    its batches full instead of splitting them by model or by style.

    A belief state an earlier run already wrote for the same model, style and query is
    read back from data_all_styles.jsonl rather than produced again, so only what is
    genuinely missing costs judge calls.

    An item whose candidate response is shorter than ``min_candidate_characters`` or
    longer than ``max_candidate_characters`` is dropped once it is sampled, before its
    belief state is built, so its aggregation and summary cost nothing. A reused belief
    state is held to the same bounds, and leaves data_all_styles.jsonl when it fails
    them.

    Returns one record per item, in the mixture's order, each carrying the provider,
    model and style that produced it. They are also written out per style, as
    ``answers_dir/data_<style>.jsonl``, and together as
    ``answers_dir/data_all_styles.jsonl``.

    Parameters
    ----------
    items: list[DatasetItem]
        Items that survived screening.
    args: argparse.Namespace
        Run arguments, supplying the models, styles and sampling settings.
    config_stem: str
        Config name of the mixture.
    answers_dir: str
        Directory the per-style records are written to.
    samples_dir: str
        Directory of the sample cache, samples.jsonl.
    seed: int
        Seed for the model and style draw, so it survives a partial reuse.
    min_candidate_characters: int
        Fewest characters an item's candidate response may have.
    max_candidate_characters: int | None
        Most characters an item's candidate response may have; None for no bound.

    Returns
    -------
    tuple[list[dict], list[dict]]
        One record per item kept, in the mixture's order; and one row per item
        dropped for its candidate response, with its "query", "dataset", "id", the
        "provider", "model_identifier" and "summary_style" it drew, its
        "candidate_response", the "filter" it failed and the "filter_reason".
    """
    combos = list(zip(args.providers, args.model_identifiers))
    rng = random.Random(seed)

    plans = []
    for item in items:
        provider, model = rng.choice(combos)
        plans.append(
            ItemPlan(
                item=item,
                provider=provider,
                model=model,
                style=rng.choice(args.summary_style),
            )
        )

    log_and_print("\nBelief state assignment:")
    drawn = Counter((plan.provider, plan.model, plan.style) for plan in plans)
    for (provider, model, style), count in sorted(drawn.items()):
        log_and_print(f"  {provider}/{model} [{style}]: {count} item(s)")

    # Belief states an earlier run already produced for the same model, style and query
    # are taken as they are: aggregating and summarizing them again would cost judge
    # calls to arrive at the same record. --redo-belief-states produces them all again
    # from the cached samples.
    all_styles_path = os.path.join(answers_dir, "data_all_styles.jsonl")
    if os.path.exists(all_styles_path) and not args.redo_belief_states:
        with open(all_styles_path) as f:
            cached = {
                (r["model_identifier"], r["summary_style"], r["query"]): r
                for r in map(json.loads, f)
            }
        for plan in plans:
            plan.record = cached.get((plan.model, plan.style, plan.item.query))

    # Items whose candidate response is too short or too long to rate are dropped
    # before their belief state is built: a reused belief state now, a fresh one once
    # its candidate response is sampled
    candidate_dropped = []

    def drop_by_candidate(plan: ItemPlan, candidate: str) -> bool:
        """Drop an item whose candidate response fails a length bound.

        Parameters
        ----------
        plan: ItemPlan
            Plan of the item.
        candidate: str
            The item's candidate response.

        Returns
        -------
        bool
            Whether the item was dropped, and added to candidate_dropped.
        """
        failed = candidate_length_filter(
            candidate=candidate,
            min_characters=min_candidate_characters,
            max_characters=max_candidate_characters,
        )
        if failed is not None:
            candidate_dropped.append(
                {
                    "query": plan.item.query,
                    "dataset": plan.item.metadata.get("dataset"),
                    "id": plan.item.metadata.get("id"),
                    "provider": plan.provider,
                    "model_identifier": plan.model,
                    "summary_style": plan.style,
                    "candidate_response": candidate,
                    "filter": failed,
                    "filter_reason": "The candidate response has "
                    f"{len(candidate.strip())} character(s).",
                }
            )

        return failed is not None

    plans = [
        plan
        for plan in plans
        if plan.record is None
        or not drop_by_candidate(plan=plan, candidate=plan.record["candidate_response"])
    ]
    pending = [plan for plan in plans if plan.record is None]
    log_and_print(
        f"\n{len(plans) - len(pending)} belief state(s) reused, {len(pending)} to "
        f"generate; {len(candidate_dropped)} reused one(s) dropped for their "
        "candidate response."
    )
    if not pending:
        return (
            finish_belief_states(
                plans=plans, answers_dir=answers_dir, config_stem=config_stem, args=args
            ),
            candidate_dropped,
        )

    secrets = import_secrets()

    # Phase 1: every item's samples, one pass per model — sampling is the one phase
    # that cannot span models, since each needs its own client. The commercial models
    # are sampled side by side, each in its own thread, while the local ones take the
    # main thread one at a time, as they share the GPU. Every model caches each block
    # as it ends, so a model that finishes early is saved even if another fails; the
    # first failure is raised once every model has stopped. The cache is shared, keyed
    # by (model, query), and is what an interrupted run resumes from.
    by_model = defaultdict(list)
    for plan in pending:
        by_model[(plan.provider, plan.model)].append(plan)

    def sample_model(provider: str, model: str, model_plans: list[ItemPlan]) -> None:
        """Sample one model for its items and hang the samples on their plans.

        Parameters
        ----------
        provider: str
            Provider serving the model.
        model: str
            Model to sample from.
        model_plans: list[ItemPlan]
            Plans of the items assigned to the model, each given its samples.

        Returns
        -------
        None
        """
        log_and_print("")
        model_samples = get_samples(
            items=[plan.item for plan in model_plans],
            cache_dir=samples_dir,
            provider=provider,
            model_identifier=model,
            secrets=secrets,
            num_samples=args.num_samples,
            temperature=args.temperature,
            candidate_temperature=args.temperature,
            max_tokens=args.max_tokens,
            batch_size=args.batch_size,
            log=log_and_print,
            local_backend=args.local_backend,
            use_batch_api=args.use_batch_api,
            system_prompts=defaults.u_tagging_study.MIXTURE_TARGET_SYSTEM_PROMPTS,
            # Sampling is the expensive part, so its blocks are looked over as they
            # come, into the run log too
            on_block=lambda samples_per_item: report_sample_block(
                samples_per_item=samples_per_item, log=log_and_print
            ),
        )
        for plan, samples in zip(model_plans, model_samples):
            plan.samples = samples

    errors = []
    commercial = {
        key: model_plans
        for key, model_plans in by_model.items()
        if key[0] != "huggingface"
    }
    with ThreadPoolExecutor(max_workers=max(len(commercial), 1)) as executor:
        futures = {
            executor.submit(
                sample_model, provider=provider, model=model, model_plans=model_plans
            ): model
            for (provider, model), model_plans in commercial.items()
        }
        for (provider, model), model_plans in by_model.items():
            if provider != "huggingface":
                continue
            try:
                sample_model(provider=provider, model=model, model_plans=model_plans)
            except Exception as error:
                log_and_print(f"Sampling {provider}/{model} failed: {error!r}")
                errors.append(error)
        for future in as_completed(futures):
            try:
                future.result()
            except Exception as error:
                log_and_print(f"Sampling {futures[future]} failed: {error!r}")
                errors.append(error)
    if errors:
        raise errors[0]

    num_reused_dropped = len(candidate_dropped)
    dropped_plans = {
        id(plan)
        for plan in pending
        if drop_by_candidate(
            plan=plan,
            candidate=next(
                sample.text for sample in plan.samples if sample.is_candidate
            ),
        )
    }
    plans = [plan for plan in plans if id(plan) not in dropped_plans]
    pending = [plan for plan in pending if id(plan) not in dropped_plans]
    log_and_print(
        f"\nDropped {len(candidate_dropped) - num_reused_dropped} sampled item(s) for "
        f"their candidate response; {len(pending)} belief state(s) to generate."
    )
    for name, count in Counter(row["filter"] for row in candidate_dropped).items():
        log_and_print(f"  {name}: {count}")
    if not pending:
        return (
            finish_belief_states(
                plans=plans, answers_dir=answers_dir, config_stem=config_stem, args=args
            ),
            candidate_dropped,
        )

    # Aggregation and summarization always run on a commercial LLM
    judge_client = get_client(
        provider=args.judge_provider,
        api_key=secrets[f"{args.judge_provider.upper()}_API_KEY"],
        use_batch_api=args.use_batch_api,
    )

    # Phase 2a: one aggregation over the whole mixture, whatever model each item came
    # from
    belief_states = aggregate(
        queries=[plan.item.query for plan in pending],
        samples_per_item=[plan.samples for plan in pending],
        model_identifier=args.judge_model_identifier,
        client=judge_client,
        batch_size=args.batch_size,
        max_tokens=defaults.u_tagging_study.MIXTURE_AGGREGATION_MAX_TOKENS,
    )
    for plan, belief_state in zip(pending, belief_states):
        plan.belief_state = belief_state

    # Phase 2b: one summarization pass, each item in the style it drew
    summarize_belief_states(
        belief_states=[plan.belief_state for plan in pending],
        style=[plan.style for plan in pending],
        client=judge_client,
        model_identifier=args.judge_model_identifier,
        max_tokens=defaults.shared.MIXTURE_SUMMARY_MAX_TOKENS,
        batch_size=args.batch_size,
    )

    for plan in pending:
        plan.record = belief_state_record(
            belief_state=plan.belief_state,
            summary_style=plan.style,
            item=plan.item,
            model_identifier=plan.model,
            provider=plan.provider,
            judge_model_identifier=args.judge_model_identifier,
            judge_provider=args.judge_provider,
            num_samples=args.num_samples,
        )
    # The samples were looked over when they were drawn
    report_canaries(
        findings=check_belief_states(
            records=[plan.record for plan in pending], samples_checked=True
        ),
        log=log_and_print,
    )

    return (
        finish_belief_states(
            plans=plans, answers_dir=answers_dir, config_stem=config_stem, args=args
        ),
        candidate_dropped,
    )


def finish_belief_states(
    plans: list["ItemPlan"],
    answers_dir: str,
    config_stem: str,
    args: argparse.Namespace,
) -> list[dict]:
    """Write the finished records out, per style and all together, and return them.

    Parameters
    ----------
    plans: list[ItemPlan]
        Items with their finished records attached.
    answers_dir: str
        Directory to write into.
    config_stem: str
        Config name, recorded in the metadata.
    args: argparse.Namespace
        Run arguments, recorded in the metadata.

    Returns
    -------
    list[dict]
        The records, in the mixture's order.
    """
    records = [plan.record for plan in plans]

    by_style = defaultdict(list)
    for record in records:
        by_style[record["summary_style"]].append(record)

    # The per-style files partition data_all_styles.jsonl — every item drew a single
    # style — so that one is what to read when the styles are to be compared rather
    # than looked at apart. It is also what the next run reuses.
    for style, style_records in by_style.items():
        path = os.path.join(answers_dir, f"data_{style}.jsonl")
        write_jsonl(path=path, rows=style_records)
        log_and_print(f"Wrote {len(style_records)} row(s) to '{path}'.")

    all_styles_path = os.path.join(answers_dir, "data_all_styles.jsonl")
    write_jsonl(path=all_styles_path, rows=records)
    log_and_print(f"Wrote {len(records)} row(s) to '{all_styles_path}'.")

    write_belief_state_metadata(
        answers_dir=answers_dir,
        config_stem=config_stem,
        plans=plans,
        args=args,
    )

    return records


def write_belief_state_metadata(
    answers_dir: str,
    config_stem: str,
    plans: list["ItemPlan"],
    args: argparse.Namespace,
) -> None:
    """Record how the mixture's belief states were produced, and by which model.

    Parameters
    ----------
    answers_dir: str
        Directory the metadata goes in.
    config_stem: str
        Mixture the belief states belong to.
    plans: list[ItemPlan]
        Items with the model and style each drew.
    args: argparse.Namespace
        Run arguments to record.

    Returns
    -------
    None
    """
    with open(os.path.join(answers_dir, "metadata.json"), "w") as f:
        json.dump(
            {
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "mixture": config_stem,
                "providers": args.providers,
                "model_identifiers": args.model_identifiers,
                "judge_provider": args.judge_provider,
                "judge_model_identifier": args.judge_model_identifier,
                "num_items": len(plans),
                "items_per_model": dict(
                    Counter(f"{plan.provider}/{plan.model}" for plan in plans)
                ),
                "items_per_summary_style": dict(Counter(plan.style for plan in plans)),
                "num_samples": args.num_samples,
                "batch_size": args.batch_size,
                "temperature": args.temperature,
                "max_tokens": args.max_tokens,
            },
            f,
            indent=2,
        )


def cached_judge_replies(
    prompts: list[str],
    keys: list[dict],
    cache_name: str,
    args: argparse.Namespace,
    answers_dir: str,
    desc: str,
    model_identifier: str | None = None,
    max_tokens: int = defaults.shared.MAX_TOKENS
    + defaults.shared.MIXTURE_SUMMARY_MAX_TOKENS,
    reasoning: bool = True,
) -> list[str]:
    """The judge model's reply to each prompt, at temperature 0, cached by key.

    Replies are cached in ``answers_dir/<cache_name>`` together with their key, so a
    prompt whose key was answered before costs nothing. The rest are sent in blocks of
    defaults.shared.MIXTURE_MAX_CONCURRENT_CALLS, or a Batch API job's worth, each block
    cached as soon as it is back.

    Parameters
    ----------
    prompts: list[str]
        User message of each call.
    keys: list[dict]
        Per prompt, aligned with prompts, the fields identifying its reply: everything
        that went into the prompt that may change, and the prompt's fingerprint.
    cache_name: str
        File name of the cache in answers_dir.
    args: argparse.Namespace
        Run arguments, supplying the judge provider and model and whether to use the
        Batch API.
    answers_dir: str
        Directory the cache lives in.
    desc: str
        Label for the progress bar.
    model_identifier: str | None
        Model of the judge's provider to reply; None takes args.judge_model_identifier.
    max_tokens: int
        Token cap of a reply, reasoning included for a model that reasons.
    reasoning: bool
        Whether the model reasons as it does by default, rather than as little as it
        can.

    Returns
    -------
    list[str]
        The reply to each prompt, in the order given.
    """
    model = model_identifier or args.judge_model_identifier
    # Replies made without reasoning are cached apart from those made with it
    keys = [
        key | {"model_identifier": model} | ({} if reasoning else {"reasoning": False})
        for key in keys
    ]
    fields = sorted(keys[0]) if keys else []
    cache_path = os.path.join(answers_dir, cache_name)
    cache = read_cache(
        path=cache_path,
        key=lambda entry: tuple(entry.get(field) for field in fields),
        value=lambda entry: entry["reply"],
    )
    pending = [
        (prompt, key)
        for prompt, key in zip(prompts, keys)
        if tuple(key[field] for field in fields) not in cache
    ]
    log_and_print(
        f"  {desc}: {args.judge_provider}/{model}, {len(prompts) - len(pending)} "
        f"reused, {len(pending)} to make."
    )
    if pending:
        client = get_client(
            provider=args.judge_provider,
            api_key=import_secrets()[f"{args.judge_provider.upper()}_API_KEY"],
            use_batch_api=args.use_batch_api,
            reasoning=reasoning,
        )
        concurrent = (
            defaults.shared.BATCH_API_BATCH_SIZE
            if client.use_batch_api
            else defaults.shared.MIXTURE_MAX_CONCURRENT_CALLS
        )
        for block in tqdm(list(batched(pending, concurrent)), desc=desc):
            answers = client.complete_batch(
                messages=[[{"role": "user", "content": prompt}] for prompt, _ in block],
                model_identifier=model,
                temperature=0.0,
                max_tokens=max_tokens,
            )
            entries = [
                key | {"reply": answer.text} for (_, key), answer in zip(block, answers)
            ]
            write_jsonl(path=cache_path, rows=entries, mode="a")
            cache.update(
                {
                    tuple(entry[field] for field in fields): entry["reply"]
                    for entry in entries
                }
            )
    return [cache[tuple(key[field] for field in fields)] for key in keys]
