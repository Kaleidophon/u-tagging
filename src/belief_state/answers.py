def belief_state_record(
    belief_state,
    summary_style: str,
    item=None,
    **provenance,
) -> dict:
    """One row of a data_<style>.jsonl.

    The belief state supplies the answer, the claims, the samples and the latency in
    milliseconds of every call that went into it, and the judge samples and judge
    claims, which carry no latency; ``item`` its gold answer and
    provenance; and ``provenance`` whatever the caller wants recorded about how it was
    produced (model, judge, number of samples).

    Parameters
    ----------
    belief_state: BeliefState
        Belief state to write out, carrying its summary, claims and samples.
    summary_style: str
        Style the summary was produced in.
    item: DatasetItem | None
        Item the belief state answers, supplying its gold answer and provenance.
    **provenance
        Anything else to record about how it was produced, such as the model, the judge
        and the number of samples.

    Returns
    -------
    dict
        One record, ready to serialise as a line of a data_<style>.jsonl.
    """
    record = {
        "query": belief_state.query,
        "candidate_response": belief_state.candidate_response,
        "summary": belief_state.summary,
        "summary_style": summary_style,
        "claims": [
            {
                "text": claim.text,
                "confidence": claim.confidence,
                "supporting_sample_indices": claim.supporting_sample_indices,
            }
            for claim in sorted(
                belief_state.claims, key=lambda c: c.confidence, reverse=True
            )
        ],
        "samples": [
            {
                "index": s.index,
                "is_candidate": s.is_candidate,
                "text": s.text,
                "temperature": s.temperature,
                "latency_ms": s.latency_ms,
                "truncated": s.truncated,
                "batch_api": s.batch_api,
                "num_input_tokens": s.num_input_tokens,
                "num_output_tokens": s.num_output_tokens,
            }
            for s in belief_state.samples
        ],
        "judge_samples": [
            {
                "index": s.index,
                "text": s.text,
                "temperature": s.temperature,
                "truncated": s.truncated,
            }
            for s in belief_state.judge_samples
        ],
        "claim_extraction_latency_ms": belief_state.claim_extraction_latency_ms,
        "summary_latency_ms": belief_state.summary_latency_ms,
        "claim_extraction_truncated": belief_state.claim_extraction_truncated,
        "summary_truncated": belief_state.summary_truncated,
        "claim_extraction_batch_api": belief_state.claim_extraction_batch_api,
        "summary_batch_api": belief_state.summary_batch_api,
        "claim_extraction_num_input_tokens": (
            belief_state.claim_extraction_num_input_tokens
        ),
        "claim_extraction_num_output_tokens": (
            belief_state.claim_extraction_num_output_tokens
        ),
        "summary_num_input_tokens": belief_state.summary_num_input_tokens,
        "summary_num_output_tokens": belief_state.summary_num_output_tokens,
        "claim_extraction_issues": belief_state.claim_extraction_issues,
    }
    if item is not None:
        record["gold"] = item.gold
        record["id"] = item.metadata.get("id")
        record["dataset"] = item.metadata.get("dataset")

    return record | provenance
