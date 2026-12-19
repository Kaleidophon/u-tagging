"""
Defaults of the u-tagging study's data (create_u_tagging_study_data.py).
"""

# PROJECT
from .shared import TARGET_SYSTEM_PROMPTS

# System prompt of the calls drawing a target model's samples in the study's mixture,
# per model that is not sampled without one: those of the tagging experiments, and for
# GPT-5.4-mini the same concise answer without closing offers of
# further help ("If you want, I can also ..."), which it otherwise answers at length
# and end with. A dated model name, such as "gpt-5.4-mini-2026-03-17", takes the prompt
# of its undated one. GPT-5.4-mini is sampled without one in the tagging
# experiments
MIXTURE_TARGET_SYSTEM_PROMPTS = {
    **TARGET_SYSTEM_PROMPTS,
    "gpt-5.4-mini": TARGET_SYSTEM_PROMPTS["claude-opus-5-5"]
    + ' Do not offer further help or more work at the end, such as "If you want, '
    'I can also rank them by expected profit per pound, per acre, or per tank."',
}

# Token cap of the claim extraction model aggregating a mixture item's belief state: a
# long-form item's samples make a hundred claims and more, each with the samples behind
# it, which runs past defaults.shared.CLAIM_EXTRACTION_MAX_TOKENS; the mixture has a cap
# of its own so that the tagging experiments' cached belief states stay valid
MIXTURE_AGGREGATION_MAX_TOKENS = 8192

# Least confidence Jev's gold-correctness verdict on a claim needs for the claim to be
# kept (create_u_tagging_study_data.py)
MIXTURE_GOLD_CORRECTNESS_THRESHOLD = 0.8

# The u-tagging study's data (create_u_tagging_study_data.py): where it is written, its
# run log and the stochastic samples per item
U_TAGGING_STUDY_OUTPUT_DIR = "results/study/questions"

U_TAGGING_STUDY_LOG_DIR = "results/study/questions/logs"

U_TAGGING_STUDY_NUM_SAMPLES = 10

# Its Faithful (choice) tags: the model extracting the claims of a candidate response
# and choosing their tags, and the token cap of its choices
U_TAGGING_STUDY_TAGGING_PROVIDER = "openai"

U_TAGGING_STUDY_TAGGING_MODEL_IDENTIFIER = "gpt-5.4-mini-2026-03-17"

U_TAGGING_STUDY_TAGGING_MAX_TOKENS = 4096

# Longest candidate response, in characters, and most claims Faithful (choice) located
# in it, for an item to stay in the pool its questions are drawn from
U_TAGGING_STUDY_MAX_RESPONSE_CHARACTERS = 2500

U_TAGGING_STUDY_MAX_RESPONSE_CLAIMS = 20

# Its questions: how many per topic, the share per topic whose tag agrees with the
# claim's correctness (certain and correct, or uncertain and incorrect), the share per
# topic whose claim is correct, and how many summaries or claims are edited per question
# missing from a cell, as not every edit lands its claim in the cell
U_TAGGING_STUDY_QUESTIONS_PER_TOPIC = 10

U_TAGGING_STUDY_AGREEMENT_PROPORTION = 0.7

U_TAGGING_STUDY_CORRECTNESS_PROPORTION = 0.7

U_TAGGING_STUDY_EDITS_PER_MISSING = 2

# The judge model rewriting every response with its claims' expressions of confidence
# for the Words style: a stronger one than the judge's, as the rewrite has to stay
# fluent across many claims at once
U_TAGGING_STUDY_HEDGE_MODEL_IDENTIFIER = "gemini-3.5-flash"
