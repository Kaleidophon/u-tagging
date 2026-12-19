"""
Prompt templates of the u-tagging experiments.

Submodules
----------
summarization       Belief-state construction: claim aggregation, the claims of a
                    candidate response with their quotes, the summary-style
                    templates, and the question Jev is asked to match claims by
                    meaning in the belief-state ablations.
tagging             Tagging a response with <certain>/<uncertain>: in one step
                    with the answer, as a second step on the model's own answer,
                    or from a belief state summary, either by tagging the response
                    or by choosing a tag for each of its claims, or by a small
                    model trained on those choices without a belief state; and the
                    questions Jev is asked about a claim, and
                    whether an item's gold answer makes a claim correct; and the
                    u-tagging study's summary edit that flips the tag of a claim, and
                    the judge's quote of the summary passage about a claim, and the
                    rewrite of a response with an expression of confidence in each claim.
claimify            Claimify claim extraction: the selection, disambiguation and
                    decomposition system prompts, the instructions that batch a
                    response's sentences into one request and quote each claim, and
                    the user prompt.

The names the experiments use are re-exported here so callers can write::

    from src.prompts import PROMPT_TEMPLATES, AGGREGATION_PROMPT, ...
"""

from .summarization import (
    AGGREGATION_PROMPT,
    CANDIDATE_CLAIM_EXTRACTION_PROMPT,
    JEV_SEMANTIC_CLUSTER_CRITERIA,
    JEV_SEMANTIC_CLUSTER_INSTRUCTIONS,
    PROMPT_TEMPLATES,
)
from .tagging import (
    AMORTIZED_TAGGING_SYSTEM_PROMPT,
    AMORTIZED_TAGGING_USER_PROMPT,
    CHOICE_TAGGING_SYSTEM_PROMPT,
    CHOICE_TAGGING_SYSTEM_PROMPTS,
    CHOICE_TAGGING_USER_PROMPTS,
    CLAIM_INCORRECT_EDIT_PROMPT,
    DIRECT_TAGGING_SYSTEM_PROMPT,
    DIRECT_TAGGING_USER_PROMPT,
    FINAL_ANSWER_MARKER,
    JEV_CLAIM_SUPPORT_CRITERIA,
    JEV_CLAIM_SUPPORT_INSTRUCTIONS,
    JEV_GOLD_CORRECTNESS_CRITERIA,
    JEV_GOLD_CORRECTNESS_INSTRUCTIONS,
    RESPONSE_FREE_HEDGE_PROMPT,
    RESPONSE_HEDGE_PROMPT,
    SELF_REFLECTION_TAGGING_SYSTEM_PROMPT,
    SELF_REFLECTION_TAGGING_USER_PROMPT,
    SUMMARY_CLAIM_SPAN_PROMPT,
    SUMMARY_TAG_EDIT_INSTRUCTIONS,
    SUMMARY_TAG_EDIT_PROMPT,
    TAGGING_CONTEXT_LABELS,
    U_TAGGING_SYSTEM_PROMPT,
    U_TAGGING_SYSTEM_PROMPTS,
    U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING,
    U_TAGGING_USER_PROMPTS,
)
from .claimify import (
    CLAIMIFY_BATCH_INSTRUCTIONS,
    CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT,
    CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT,
    CLAIMIFY_QUOTE_INSTRUCTIONS,
    CLAIMIFY_SELECTION_SYSTEM_PROMPT,
    CLAIMIFY_USER_PROMPT,
)

__all__ = [
    "AGGREGATION_PROMPT",
    "CANDIDATE_CLAIM_EXTRACTION_PROMPT",
    "JEV_SEMANTIC_CLUSTER_CRITERIA",
    "JEV_SEMANTIC_CLUSTER_INSTRUCTIONS",
    "PROMPT_TEMPLATES",
    "AMORTIZED_TAGGING_SYSTEM_PROMPT",
    "AMORTIZED_TAGGING_USER_PROMPT",
    "CHOICE_TAGGING_SYSTEM_PROMPT",
    "CHOICE_TAGGING_SYSTEM_PROMPTS",
    "CHOICE_TAGGING_USER_PROMPTS",
    "CLAIM_INCORRECT_EDIT_PROMPT",
    "DIRECT_TAGGING_SYSTEM_PROMPT",
    "DIRECT_TAGGING_USER_PROMPT",
    "FINAL_ANSWER_MARKER",
    "JEV_CLAIM_SUPPORT_CRITERIA",
    "JEV_CLAIM_SUPPORT_INSTRUCTIONS",
    "JEV_GOLD_CORRECTNESS_CRITERIA",
    "JEV_GOLD_CORRECTNESS_INSTRUCTIONS",
    "RESPONSE_FREE_HEDGE_PROMPT",
    "RESPONSE_HEDGE_PROMPT",
    "SELF_REFLECTION_TAGGING_SYSTEM_PROMPT",
    "SELF_REFLECTION_TAGGING_USER_PROMPT",
    "SUMMARY_CLAIM_SPAN_PROMPT",
    "SUMMARY_TAG_EDIT_INSTRUCTIONS",
    "SUMMARY_TAG_EDIT_PROMPT",
    "TAGGING_CONTEXT_LABELS",
    "U_TAGGING_SYSTEM_PROMPT",
    "U_TAGGING_SYSTEM_PROMPTS",
    "U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING",
    "U_TAGGING_USER_PROMPTS",
    "CLAIMIFY_BATCH_INSTRUCTIONS",
    "CLAIMIFY_DECOMPOSITION_SYSTEM_PROMPT",
    "CLAIMIFY_DISAMBIGUATION_SYSTEM_PROMPT",
    "CLAIMIFY_QUOTE_INSTRUCTIONS",
    "CLAIMIFY_SELECTION_SYSTEM_PROMPT",
    "CLAIMIFY_USER_PROMPT",
]
