"""
Sampling a model over a list of items — phase 1 of a belief state run.

``get_samples()`` is the entry point: it draws ``num_samples`` stochastic responses plus
one candidate response per item — greedy, unless ``candidate_temperature`` says
otherwise — and keeps every sample any run has ever drawn in a single cache per
dataset, ``<cache_dir>/samples.jsonl``,

one record per (model, query). Anything already in there is reused; only what is missing
is sampled: a set with fewer stochastic samples than asked for is topped up with the
missing ones, and a set with more gives its first ``num_samples``. Further caches, such
as those of runs with another number of samples, can be read for sets this one lacks.
Each finished batch of items is appended before the next one starts,
so an interrupted run resumes from what it got. With a client using a Batch API, every
block's jobs go out at once and each block is appended as its jobs end. Because the cache is keyed by model and query
rather than by position, it survives a changed item count, a changed assignment of
models to items, and a reordered mixture.

Everything here is organised around one queue of generations spanning all items, so
batches stay full regardless of item boundaries.

``parse_claim_lines()`` sits here too: it reads the CLAIMS: block a judge replies with,
and is shared by every pass that asks for one — aggregating samples into a belief state
and reading the claims back out of a finished summary alike.
"""

# STD
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from itertools import batched
import os
import re
import threading

# EXT
from tqdm import tqdm

# PROJECT
from . import defaults
from .belief_state.base import Sample
from .client import LazyClient, LLMClient, get_client, sample_in_batches
from .jsonl import read_cache, read_jsonl, write_jsonl

# Held while a block is appended to a samples cache, so that models sampled in parallel
# threads into the same file never interleave their lines
_CACHE_LOCK = threading.Lock()


def parse_claim_lines(raw: str) -> list[tuple[str | None, str]]:
    """Read a CLAIMS: block into one (support field, claim text) pair per claim.

    The block is the shape AGGREGATION_PROMPT asks for: a "CLAIMS:" header followed by one claim per line, each optionally prefixed
    with "<supporting response numbers> |". Bullets and numbering a model adds of its
    own accord are stripped, and lines carrying no claim text are dropped.

    Parameters
    ----------
    raw: str
        Raw judge reply.

    Returns
    -------
    list[tuple[str | None, str]]
        Per claim, whatever stood before its "|" — None when the line has no "|" — and
        the claim text.
    """
    claims = []
    for line in raw.replace("CLAIMS:", "").strip().splitlines():
        line = line.strip().lstrip("-*•").strip()

        # A model that numbers its claims anyway ("1. ...", "2) ..."), which a bare
        # number opening a claim ("1998 was the year ...") must not be mistaken for
        head, separator, tail = line.partition(" ")
        if separator and head.endswith((".", ")")) and head[:-1].isdigit():
            line = tail.strip()

        support, separator, text = line.partition("|")
        text = text.strip() if separator else support.strip()
        if text:
            claims.append((support.strip() if separator else None, text))

    return claims


def load_samples_cache(path: str) -> dict[tuple[str, str], list[Sample]]:
    """Read the cache as {(model, query): samples}.

    Reading stops at the first unparseable line: a run killed mid-write can leave a
    truncated final record, since writes are flushed in fixed-size chunks that need not
    end on a line boundary. Everything before it is still usable. A later record for the
    same key wins, so re-sampling a query simply appends.

    Parameters
    ----------
    path: str
        Cache file to read. A path that does not exist reads as an empty cache.

    Returns
    -------
    dict[tuple[str, str], list[Sample]]
        The samples drawn for each (model identifier, query) pair.
    """
    return read_cache(
        path=path,
        key=lambda record: (record["model_identifier"], record["query"]),
        value=lambda record: [Sample(**sample) for sample in record["samples"]],
    )


def append_samples(
    path: str, model_identifier: str, samples_per_item: list[tuple[str, list[Sample]]]
) -> None:
    """Append samples to the cache, one record per item.

    Opened and closed per call so each block reaches the OS before the next one starts:
    if the process is killed outright, the blocks already written survive. Appends from
    several threads go one at a time, so models sampled in parallel can share a cache.

    Parameters
    ----------
    path: str
        Cache file to append to. Its directory is created if missing.
    model_identifier: str
        Model the samples were drawn from, stored on every record as part of its key.
    samples_per_item: list[tuple[str, list[Sample]]]
        One (query, samples) pair per item.

    Returns
    -------
    None
    """
    rows = [
        {
            "model_identifier": model_identifier,
            "query": query,
            "samples": [sample.model_dump() for sample in samples],
        }
        for query, samples in samples_per_item
    ]
    with _CACHE_LOCK:
        write_jsonl(path=path, rows=rows, mode="a")


def build_sampling_client(
    provider: str,
    model_identifier: str,
    secrets: dict,
    local_backend: str = "transformers",
    use_batch_api: bool = False,
) -> LLMClient:
    """Sampling client for the target model (local or commercial).

    Parameters
    ----------
    provider: str
        Provider serving the model: "anthropic", "openai", "gemini" or "huggingface".
    model_identifier: str
        Model to sample from. Only a local provider needs it at construction time.
    secrets: dict
        API keys by "<PROVIDER>_API_KEY", unused for a local provider.
    local_backend: str
        Engine that runs a local model: "transformers" or "vllm".
    use_batch_api: bool
        Whether an Anthropic, OpenAI or Gemini client sends its batches through the
        provider's Batch API.

    Returns
    -------
    LLMClient
        Client ready to serve completions from that model; for a local model, one
        that loads it on its first completion.
    """
    # A local model is loaded on its first completion, so that a run served wholly
    # from its caches never loads it
    if provider == "huggingface":
        return LazyClient(
            build=lambda: get_client(
                provider=provider,
                model_identifier=model_identifier,
                local_backend=local_backend,
            )
        )

    return get_client(
        provider=provider,
        api_key=secrets[f"{provider.upper()}_API_KEY"],
        use_batch_api=use_batch_api,
    )


def _sample_block(
    items,
    client: LLMClient,
    model_identifier: str,
    num_samples: int,
    temperature: float | None,
    max_tokens: int,
    batch_size: int,
    candidate_temperature: float | None = 0.0,
    progress: tqdm | None = None,
    with_candidate: bool = True,
    system: str | None = None,
) -> list[tuple[str, list[Sample]]]:
    """Draw the stochastic samples and the candidate response for one block of items.

    Sampling is decoupled from the item loop. A single queue of stochastic tasks (one
    per (item, sample) pair, ``len(items) * num_samples`` in total) is consumed in
    ``batch_size`` chunks, and the candidate responses (one per item) form a second
    queue. Each task remembers which item it belongs to so results can be regrouped
    afterwards. This keeps every batch full regardless of item boundaries and works for
    both API clients (concurrent requests) and the HuggingFace client (padded GPU
    batches).

    Parameters
    ----------
    items: list[DatasetItem]
        Items to sample, one block's worth.
    client: LLMClient
        Client serving the model.
    model_identifier: str
        Model to sample from.
    num_samples: int
        Stochastic samples per item, on top of the one candidate response.
    temperature: float | None
        Temperature for the stochastic samples; None decodes them with the model's
        default parameters.
    max_tokens: int
        Token cap per generation.
    batch_size: int
        Generations per call to the client.
    candidate_temperature: float | None
        Temperature for the candidate response: 0 decodes it greedily, None with the
        model's default decoding parameters.
    progress: tqdm | None
        Bar to advance, one unit per generation.
    with_candidate: bool
        Whether a candidate response is drawn per item. Without, the second queue is
        left out and the samples are the stochastic ones alone.
    system: str | None
        System prompt of every generation, kept in each sample's metadata under
        "system". None sends none and keeps nothing.

    Returns
    -------
    list[tuple[str, list[Sample]]]
        One (query, samples) pair per item, in the order given.
    """
    messages_per_item = [[{"role": "user", "content": item.query}] for item in items]

    # Stochastic queue: num_samples tasks per item, each tagged with its item index.
    stochastic_owners = [
        item_idx for item_idx in range(len(items)) for _ in range(num_samples)
    ]
    shared = dict(
        client=client,
        model_identifier=model_identifier,
        max_tokens=max_tokens,
        batch_size=batch_size,
        progress=progress,
        system=system,
    )
    stochastic_queue = dict(
        messages_list=[messages_per_item[owner] for owner in stochastic_owners],
        temperature=temperature,
        desc="Sampling (stochastic)",
    )
    # Candidate queue: one task per item, at the candidate response's own temperature.
    candidate_queue = dict(
        messages_list=messages_per_item,
        temperature=candidate_temperature,
        desc="Sampling (candidate)",
    )

    if client.use_batch_api:
        # Both queues' jobs go out at once and are waited for together
        with ThreadPoolExecutor(max_workers=2) as executor:
            stochastic_future = executor.submit(
                sample_in_batches, **shared, **stochastic_queue
            )
            candidate_future = (
                executor.submit(sample_in_batches, **shared, **candidate_queue)
                if with_candidate
                else None
            )
            stochastic_results = stochastic_future.result()
            candidate_results = (
                candidate_future.result() if candidate_future is not None else []
            )
    else:
        stochastic_results = sample_in_batches(**shared, **stochastic_queue)
        candidate_results = (
            sample_in_batches(**shared, **candidate_queue) if with_candidate else []
        )

    # Regroup stochastic results back onto their originating item.
    stochastic_by_item: list[list] = [[] for _ in items]
    for owner, result in zip(stochastic_owners, stochastic_results):
        stochastic_by_item[owner].append(result)

    metadata = {"system": system} if system is not None else {}
    samples_per_item = []
    for item_idx, item in enumerate(items):
        stochastic_samples = [
            Sample(
                text=result.text,
                temperature=temperature,
                index=sample_idx,
                latency_ms=result.latency_ms,
                truncated=result.truncated,
                batch_api=result.batch_api,
                num_input_tokens=result.num_input_tokens,
                num_output_tokens=result.num_output_tokens,
                metadata=metadata,
            )
            for sample_idx, result in enumerate(stochastic_by_item[item_idx])
        ]
        candidate_samples = [
            Sample(
                text=candidate.text,
                temperature=candidate_temperature,
                index=num_samples,
                latency_ms=candidate.latency_ms,
                truncated=candidate.truncated,
                batch_api=candidate.batch_api,
                num_input_tokens=candidate.num_input_tokens,
                num_output_tokens=candidate.num_output_tokens,
                is_candidate=True,
                metadata=metadata,
            )
            for candidate in candidate_results[item_idx : item_idx + 1]
        ]
        samples_per_item.append((item.query, stochastic_samples + candidate_samples))

    return samples_per_item


def get_samples(
    items,
    cache_dir: str,
    provider: str,
    model_identifier: str,
    secrets: dict,
    num_samples: int,
    temperature: float | None,
    max_tokens: int,
    batch_size: int,
    reuse_cache: bool = True,
    log: Callable[[str], None] = print,
    client: LLMClient | None = None,
    local_backend: str = "transformers",
    candidate_temperature: float | None = 0.0,
    on_block: Callable[..., None] | None = None,
    replace_cache: bool = False,
    with_candidate: bool = True,
    fallback_paths: list[str] = (),
    use_batch_api: bool = False,
    system_prompts: dict[str, str] | None = None,
    cache_name: str = "samples.jsonl",
) -> list[list[Sample]]:
    """The samples for ``items`` under ``model_identifier``, in the order given.

    A model with a system prompt in ``system_prompts``, by default
    defaults.shared.TARGET_SYSTEM_PROMPTS, is sampled under it,
    and only its samples drawn under that same prompt are reused; a model without one
    reuses only samples drawn without any.

    Whatever the cache already holds for this model is reused. Of an item's sets in the
    cache and in the ``fallback_paths``, the one with the most stochastic samples is
    reused: its first ``num_samples``, topped up with fresh ones when it has fewer, and
    with a fresh candidate response when one is asked for and it has none. The samples
    are renumbered from 0, the candidate response last. A set that is not the cache's
    own is appended to the cache, so that the cache alone holds every set it returns,
    except a set cut from a larger one it holds. What is missing is sampled in blocks of
    ``batch_size`` items, or with a client using a Batch API in blocks of as many items
    as make up about defaults.shared.BATCH_API_BATCH_SIZE generations, one job's worth. Each
    block is appended to the cache before the next one starts, so an interrupted run
    resumes from what it managed, losing at most the block it was in. With a client
    using a Batch API, the jobs of every block go out at once, and each block is
    appended as soon as its jobs end; a block that fails raises once the others have
    been appended. The sampling
    client is built only if something is actually missing, which for a local provider is
    the difference between loading a checkpoint and not.

    Parameters
    ----------
    items: list[DatasetItem]
        Items to sample, identified by their query.
    cache_dir: str
        Directory of the cache, usually one per dataset or mixture.
    provider: str
        Provider serving the model.
    model_identifier: str
        Model to sample from, and half of every cache key.
    secrets: dict
        API keys by "<PROVIDER>_API_KEY".
    num_samples: int
        Stochastic samples per item, on top of the one candidate response.
    temperature: float | None
        Temperature for the stochastic samples; None decodes them with the model's
        default parameters.
    max_tokens: int
        Token cap per generation.
    batch_size: int
        Generations per call to the client, and items per block appended to the
        cache, which bounds what an interruption costs, unless the client uses a
        Batch API.
    reuse_cache: bool
        Whether samples already in the cache are reused. False samples every item
        afresh; the fresh samples are still appended and supersede the old ones.
        False also leaves the ``fallback_paths`` unread.
    log: Callable[[str], None]
        Where progress messages go.
    client: LLMClient | None
        Client already serving the model, used instead of building one, so that a
        local model the caller holds is not loaded a second time.
    local_backend: str
        Engine that runs a local model when the client is built here: "transformers"
        or "vllm".
    candidate_temperature: float | None
        Temperature for the candidate response: 0 decodes it greedily, None with the
        model's default decoding parameters. Not part of the cache key, so samples
        cached under another setting are reused as they are.
    on_block: Callable[..., None] | None
        Called with every block right after it is appended to the cache, with its
        (query, samples) pairs as ``samples_per_item``. None calls nothing.
    replace_cache: bool
        Whether everything the cache holds for this model is removed from it before
        sampling, so that only the fresh samples remain. The samples of other models
        in the same file are kept. Takes effect together with ``reuse_cache=False``.
    with_candidate: bool
        Whether a candidate response is drawn per item on top of the stochastic
        samples. A cached set with a candidate response keeps it either way.
    fallback_paths: list[str]
        Further caches read for this model's sets, e.g. those of runs at the same
        temperature with another number of samples. Missing files read as empty.
    use_batch_api: bool
        Whether the client built when none is given sends an Anthropic, OpenAI or
        Gemini model's batches through the provider's Batch API.
    system_prompts: dict[str, str] | None
        System prompt per model sampled under one; a model missing from it is sampled
        without any. None uses defaults.shared.TARGET_SYSTEM_PROMPTS.
    cache_name: str
        File name of the cache in ``cache_dir``.

    Returns
    -------
    list[list[Sample]]
        The samples for each item, in the order the items were given.
    """
    path = os.path.join(cache_dir, cache_name)
    # A dated model name, such as "gpt-5.4-mini-2026-03-17", falls back on the prompt of
    # its undated one, "gpt-5.4-mini"
    prompts = (
        defaults.shared.TARGET_SYSTEM_PROMPTS
        if system_prompts is None
        else system_prompts
    )
    system = prompts.get(model_identifier) or prompts.get(
        re.sub(r"-\d{4}-\d{2}-\d{2}$", "", model_identifier)
    )
    if replace_cache and os.path.exists(path):
        write_jsonl(
            path=path,
            rows=[
                record
                for record in read_jsonl(path)
                if record["model_identifier"] != model_identifier
            ],
            mode="w",
        )
    own = load_samples_cache(path) if reuse_cache else {}

    def _matching(samples: list[Sample]) -> list[Sample]:
        # The samples drawn under this model's system prompt, the set itself when all
        # of them were, so that a set of this cache is still known as its own
        matching = [
            sample for sample in samples if sample.metadata.get("system") == system
        ]
        return samples if len(matching) == len(samples) else matching

    # Per query, the reusable set with the most stochastic samples
    reusable = {
        query: _matching(samples=samples)
        for (model, query), samples in own.items()
        if model == model_identifier
    }
    for fallback_path in fallback_paths if reuse_cache else ():
        for (model, query), samples in load_samples_cache(fallback_path).items():
            samples = _matching(samples=samples)
            if model == model_identifier and sum(
                not sample.is_candidate for sample in samples
            ) > sum(not sample.is_candidate for sample in reusable.get(query, [])):
                reusable[query] = samples

    # Per query, the stochastic samples and candidate response kept, and by query the
    # number of stochastic samples missing and whether the candidate response is
    kept, missing = {}, {}
    for item in items:
        samples = reusable.get(item.query, [])
        stochastic = [sample for sample in samples if not sample.is_candidate]
        candidate = [sample for sample in samples if sample.is_candidate]
        kept[item.query] = (stochastic[:num_samples], candidate)
        num_missing = max(num_samples - len(stochastic), 0)
        if num_missing or (with_candidate and not candidate):
            missing[item.query] = (num_missing, with_candidate and not candidate)

    def _merge(query: str, fresh: list[Sample]) -> list[Sample]:
        stochastic, candidate = kept[query]
        stochastic = stochastic + [
            sample for sample in fresh if not sample.is_candidate
        ]
        candidate = candidate or [sample for sample in fresh if sample.is_candidate]
        return [
            sample.model_copy(update={"index": index})
            for index, sample in enumerate(stochastic + candidate)
        ]

    sets = {query: _merge(query=query, fresh=[]) for query in kept}
    # Sets read from another cache, so that this one holds them. One cut from a larger
    # set of this cache is not written, which would supersede that set
    complete = [
        (query, samples)
        for query, samples in sets.items()
        if query not in missing
        and reusable[query] is not own.get((model_identifier, query))
    ]
    if complete:
        append_samples(
            path=path, model_identifier=model_identifier, samples_per_item=complete
        )

    if not missing:
        log(f"Reusing {len(kept)} cached sample set(s) from '{path}'.")
    else:
        num_topped_up = sum(1 for query in missing if reusable.get(query))
        log(
            f"Sampling for {len(missing)} item(s) with {provider}/{model_identifier}: "
            f"{len(missing) - num_topped_up} afresh, {num_topped_up} topped up "
            f"({len(kept) - len(missing)} cached in full)."
        )
        client = client or build_sampling_client(
            provider=provider,
            model_identifier=model_identifier,
            secrets=secrets,
            local_backend=local_backend,
            use_batch_api=use_batch_api,
        )
        items_by_query = {item.query: item for item in items}
        # Items missing the same samples are sampled together
        groups = {}
        for query, need in missing.items():
            groups.setdefault(need, []).append(items_by_query[query])

        # One generation per unit: the stochastic samples and candidates missing
        with tqdm(
            total=sum(
                num_missing + needs_candidate
                for num_missing, needs_candidate in missing.values()
            ),
            desc="Sampling",
            unit="gen",
        ) as progress:
            # Per block, its items and the samples they miss. A client using a Batch
            # API samples blocks of about one job's generations, so that each job's
            # samples are cached as it ends
            blocks = [
                (list(block), num_missing, needs_candidate)
                for (num_missing, needs_candidate), group in groups.items()
                for block in batched(
                    group,
                    max(
                        defaults.shared.BATCH_API_BATCH_SIZE
                        // (num_missing + needs_candidate),
                        1,
                    )
                    if client.use_batch_api
                    else batch_size,
                )
            ]

            def _sample(block, num_missing, needs_candidate):
                return _sample_block(
                    items=block,
                    client=client,
                    model_identifier=model_identifier,
                    num_samples=num_missing,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    batch_size=batch_size,
                    candidate_temperature=candidate_temperature,
                    progress=progress,
                    with_candidate=needs_candidate,
                    system=system,
                )

            def _store(fresh_per_item):
                block_samples = []
                for query, fresh in fresh_per_item:
                    merged = _merge(query=query, fresh=fresh)
                    block_samples.append((query, merged))
                append_samples(
                    path=path,
                    model_identifier=model_identifier,
                    samples_per_item=block_samples,
                )
                if on_block is not None:
                    on_block(samples_per_item=block_samples)
                sets.update(block_samples)

            if client.use_batch_api:
                # Every block's jobs go out at once; the blocks are cached here, one
                # at a time, in the order their jobs end
                errors = []
                with ThreadPoolExecutor(max_workers=len(blocks)) as executor:
                    futures = [
                        executor.submit(
                            _sample,
                            block=block,
                            num_missing=num_missing,
                            needs_candidate=needs_candidate,
                        )
                        for block, num_missing, needs_candidate in blocks
                    ]
                    for future in as_completed(futures):
                        try:
                            fresh_per_item = future.result()
                        except Exception as error:
                            errors.append(error)
                            continue
                        _store(fresh_per_item=fresh_per_item)
                if errors:
                    raise errors[0]
            else:
                for block, num_missing, needs_candidate in blocks:
                    fresh_per_item = _sample(
                        block=block,
                        num_missing=num_missing,
                        needs_candidate=needs_candidate,
                    )
                    _store(fresh_per_item=fresh_per_item)

        log(f"Saved samples to '{path}'.")

    return [sets[item.query] for item in items]
