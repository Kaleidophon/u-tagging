"""
Turning sampled LLM responses into a BeliefState, and that BeliefState into a summary.

aggregate() sends all samples to the model using the AGGREGATION_PROMPT and
parses the structured response into a BeliefState. The aggregation model can
differ from the sampling model. Aggregation is run at temperature 0 to produce
a deterministic summary and claim list.

extract_candidate_claims() lists the claims of each item's candidate response, the one
response a tagging approach tags, each with the quote of the response it is made in
and that quote's place in the response. It reads the candidate alone, apart from the
belief state, whose claims come from the stochastic samples and have no place in it.

summarize_belief_states() then writes a summary onto each belief state in a chosen
presentation style. It is a separate step because one set of belief states is often
summarized several times over, once per style, each pass overwriting the last summary.

All three call their model under its system prompt in
defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS, and without one for a model not in it.
"""

# EXT
from tqdm import tqdm

# PROJECT
from .base import BeliefState, Claim, Sample
from .. import defaults
from ..claimify import locate_quote
from ..client import LLMClient, sample_in_batches
from ..sampling import parse_claim_lines
from ..prompts import AGGREGATION_PROMPT, CANDIDATE_CLAIM_EXTRACTION_PROMPT


def build_aggregation_prompt(query: str, stochastic: list[Sample]) -> str:
    """Build the claim extraction prompt of one item.

    Parameters
    ----------
    query: str
        Query the samples answer.
    stochastic: list[Sample]
        Stochastic samples of the item, the candidate response left out.

    Returns
    -------
    str
        The prompt to send.
    """
    return AGGREGATION_PROMPT.format(
        n=len(stochastic),
        query=query,
        samples="\n\n".join(
            f"[{sample.index + 1}] {sample.text}" for sample in stochastic
        ),
    )


def aggregate(
    queries: list[str],
    samples_per_item: list[list[Sample]],
    model_identifier: str,
    client: LLMClient,
    max_tokens: int = defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS,
    batch_size: int = 1,
    progress: tqdm | None = None,
) -> list[BeliefState]:
    """Aggregate each item's samples into a BeliefState using an LLM.

    Claims are extracted from the stochastic samples alone, and a claim's confidence is
    the share of them that make it. The candidate response is kept on the belief state
    but takes no part in it: it is neither shown to the model nor counted as support.

    The aggregation prompt for every item is dispatched via complete_batch in chunks of
    ``batch_size`` (concurrent requests for API clients, one padded GPU batch for the
    HuggingFace client) instead of one item at a time.

    Parameters
    ----------
    queries: list[str]
        The question each item asked.
    samples_per_item: list[list[Sample]]
        Samples drawn for each query, aligned with queries, the candidate response
        among them.
    model_identifier: str
        Model performing the aggregation.
    client: LLMClient
        Client serving that model.
    max_tokens: int
        Token cap of the reply listing an item's claims.
    batch_size: int
        Aggregation prompts dispatched per call.
    progress: tqdm | None
        Bar spanning several calls, advanced one unit per prompt. None shows a bar
        for this call alone.

    Returns
    -------
    list[BeliefState]
        One belief state per query, in the order given.
    """
    stochastic_per_item = [
        [sample for sample in samples if not sample.is_candidate]
        for samples in samples_per_item
    ]
    prompts = [
        [
            {
                "role": "user",
                "content": build_aggregation_prompt(query=query, stochastic=stochastic),
            }
        ]
        for query, stochastic in zip(queries, stochastic_per_item)
    ]

    results = sample_in_batches(
        client=client,
        messages_list=prompts,
        model_identifier=model_identifier,
        temperature=0.0,
        max_tokens=max_tokens,
        system=defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS.get(model_identifier),
        batch_size=batch_size,
        desc="Aggregating",
        progress=progress,
    )

    belief_states = []
    for query, samples, stochastic, result in zip(
        queries, samples_per_item, stochastic_per_item, results
    ):
        claims, issues = _parse_aggregation_response(
            raw=result.text, samples=stochastic
        )
        belief_states.append(
            BeliefState(
                query=query,
                samples=samples,
                claims=claims,
                claim_extraction_latency_ms=result.latency_ms,
                claim_extraction_truncated=result.truncated,
                claim_extraction_batch_api=result.batch_api,
                claim_extraction_num_input_tokens=result.num_input_tokens,
                claim_extraction_num_output_tokens=result.num_output_tokens,
                claim_extraction_issues=issues,
            )
        )

    return belief_states


def extract_candidate_claims(
    queries: list[str],
    candidate_responses: list[str],
    model_identifier: str,
    client: LLMClient,
    max_tokens: int = defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS,
    batch_size: int = 1,
    progress: tqdm | None = None,
) -> list[dict]:
    """List the claims of each candidate response, each located by its quote.

    The model is asked for the claims of the response with
    CANDIDATE_CLAIM_EXTRACTION_PROMPT, at temperature 0, every claim with the quote of
    the response it is made in. locate_quote() finds each quote in the response,
    looking from the end of the quote before it on, as the claims follow the response,
    and anywhere in the response when not found there. A quote keeps none of the markdown emphasis it may
    open or close with, so that its span starts and ends on its words. A claim given
    without a quote, or whose quote the response does not hold, is kept unlocated.

    Parameters
    ----------
    queries: list[str]
        The question each item asked.
    candidate_responses: list[str]
        The candidate response of each item, aligned with queries.
    model_identifier: str
        Model extracting the claims.
    client: LLMClient
        Client serving that model.
    max_tokens: int
        Token cap of the reply listing a response's claims.
    batch_size: int
        Prompts dispatched per call.
    progress: tqdm | None
        Bar spanning several calls, advanced one unit per prompt. None shows a bar
        for this call alone.

    Returns
    -------
    list[dict]
        Per item, in the order given, its "claims", each with its "text", its "quote"
        (None when the reply gave none) and the "start" and "end" character offsets of
        the quote in the response (None when not located), as insert_claim_tags()
        takes them; and the "latency_ms", "truncated", "batch_api",
        "num_input_tokens" and "num_output_tokens" of the call.
    """
    results = sample_in_batches(
        client=client,
        messages_list=[
            [
                {
                    "role": "user",
                    "content": CANDIDATE_CLAIM_EXTRACTION_PROMPT.format(
                        query=query, response=response
                    ),
                }
            ]
            for query, response in zip(queries, candidate_responses)
        ],
        model_identifier=model_identifier,
        temperature=0.0,
        max_tokens=max_tokens,
        system=defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS.get(model_identifier),
        batch_size=batch_size,
        desc="Extracting candidate claims",
        progress=progress,
    )

    extracted = []
    for response, result in zip(candidate_responses, results):
        claims = []
        # Where the search for the next quote starts: the end of the last located one,
        # so that a quote the response repeats is found where the response repeats it.
        # A quote overlapping the one before it is found by the search of the whole
        # response that follows a failed one
        cursor = 0
        for quote, text in parse_claim_lines(raw=result.text):
            quote = quote.strip("*_` ") if quote is not None else None
            span = (
                locate_quote(quote=quote, response=response, start=cursor)
                if quote
                else None
            )
            if span is not None:
                cursor = span[1]
            claims.append(
                {
                    "text": text,
                    "quote": quote or None,
                    "start": span[0] if span else None,
                    "end": span[1] if span else None,
                }
            )
        extracted.append(
            {
                "claims": claims,
                "latency_ms": result.latency_ms,
                "truncated": result.truncated,
                "batch_api": result.batch_api,
                "num_input_tokens": result.num_input_tokens,
                "num_output_tokens": result.num_output_tokens,
            }
        )

    return extracted


def _parse_aggregation_response(
    raw: str, samples: list[Sample]
) -> tuple[list[Claim], dict[str, int]]:
    """Turn the judge's CLAIMS: block into claims with their supporting samples.

    A claim named without its supporting samples is dropped, one whose support
    cannot be read is counted as supported by every sample, and a sample a claim
    cites more than once is kept once. All three are counted, so that the canaries can
    warn about a reply that was not parsed sensibly.

    Parameters
    ----------
    raw: str
        Raw aggregation reply.
    samples: list[Sample]
        Stochastic samples the claims are drawn from, used to resolve the indices it
        cites and as what a claim's confidence is a share of.

    Returns
    -------
    tuple[list[Claim], dict[str, int]]
        The claims it named, each with its confidence and supporting samples, and the
        "num_claims_without_support", "num_unparseable_supports" and
        "num_repeated_supports" among them.
    """
    claims: list[Claim] = []
    issues = {
        "num_claims_without_support": 0,
        "num_unparseable_supports": 0,
        "num_repeated_supports": 0,
    }

    for support, text in parse_claim_lines(raw):
        # A claim named without the responses supporting it says nothing about how
        # confident the model is in it
        if support is None:
            issues["num_claims_without_support"] += 1
            continue

        try:
            indices = [int(x.strip()) - 1 for x in support.split(",") if x.strip()]
        except ValueError:
            issues["num_unparseable_supports"] += 1
            indices = list(range(len(samples)))

        # A sample the reply cites twice supports the claim once
        if len(set(indices)) != len(indices):
            issues["num_repeated_supports"] += 1
            indices = list(dict.fromkeys(indices))

        claims.append(
            Claim(
                text=text,
                confidence=len(indices) / len(samples),
                supporting_sample_indices=indices,
            )
        )

    return claims, issues


def summarize_belief_states(
    belief_states: list[BeliefState],
    style: str | list[str],
    client: LLMClient,
    model_identifier: str,
    max_tokens: int,
    batch_size: int = 1,
    progress: tqdm | None = None,
) -> None:
    """Write a summary onto each belief state, in place.

    ``style`` is either one style for all of them, or one style per belief state. The
    per-state form is dispatched in the same batched pass as the uniform one — the style
    only decides which prompt a belief state is given — so a mixture whose items were
    assigned different presentations still summarizes in one go.

    Summaries are generated at temperature 0: the presentation of a belief state should
    not add variation of its own on top of the samples it already describes.

    Parameters
    ----------
    belief_states: list[BeliefState]
        Belief states to summarize. Their summary field is written in place.
    style: str | list[str]
        One style for all of them, or one style per belief state.
    client: LLMClient
        Client serving the summarizing model.
    model_identifier: str
        Model that writes the summaries.
    max_tokens: int
        Token cap per summary.
    batch_size: int
        Summary prompts dispatched per call.
    progress: tqdm | None
        Bar spanning several calls, advanced one unit per prompt. None shows a bar
        for this call alone.

    Returns
    -------
    None
    """
    styles = [style] * len(belief_states) if isinstance(style, str) else style
    assert len(styles) == len(belief_states), (
        f"Got {len(styles)} style(s) for {len(belief_states)} belief state(s): pass one "
        f"style for all of them, or exactly one per belief state."
    )

    # The "samples" baseline is built locally, without an LLM call
    for belief_state, belief_state_style in zip(belief_states, styles):
        if belief_state_style == "samples":
            belief_state.summarize(
                style=belief_state_style,
                client=client,
                model_identifier=model_identifier,
            )

    prompted = [
        (belief_state, belief_state_style)
        for belief_state, belief_state_style in zip(belief_states, styles)
        if belief_state_style != "samples"
    ]
    if not prompted:
        return

    summary_results = sample_in_batches(
        client=client,
        messages_list=[
            [
                {
                    "role": "user",
                    "content": belief_state.build_summary_prompt(belief_state_style),
                }
            ]
            for belief_state, belief_state_style in prompted
        ],
        model_identifier=model_identifier,
        temperature=0.0,
        max_tokens=max_tokens,
        system=defaults.shared.BELIEF_STATE_SYSTEM_PROMPTS.get(model_identifier),
        batch_size=batch_size,
        desc=f"Summarizing ({', '.join(dict.fromkeys(styles))})",
        progress=progress,
    )
    for (belief_state, _), result in zip(prompted, summary_results):
        belief_state.summary = result.text
        belief_state.summary_latency_ms = result.latency_ms
        belief_state.summary_truncated = result.truncated
        belief_state.summary_batch_api = result.batch_api
        belief_state.summary_num_input_tokens = result.num_input_tokens
        belief_state.summary_num_output_tokens = result.num_output_tokens
