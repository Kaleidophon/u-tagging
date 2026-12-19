"""
Defaults of the u-tagging experiments: run_tagging_experiments.py, the presenter, the
ablations and the latency estimates.
"""

# EXT
import nltk
from nltk.corpus import stopwords

# Support among the judge samples from which on a claim's silver tag is certain
CERTAIN_SUPPORT_THRESHOLD = 0.5

JEV_SUPPORT_CONFIDENCE_THRESHOLD = 0.8

# Bootstrap draws behind the standard deviations and significance tests of
# present_tagging_results.py
PRESENTATION_NUM_BOOTSTRAP_SAMPLES = 1_000

# Items per dataset whose tagged responses present_tagging_results.py writes out as
# examples, every approach's next to the silver tags
PRESENTATION_NUM_EXAMPLES = 10

# Addition to the direct baseline's system prompt, per model that needs one. The
# models of the Claude 5 family otherwise write and tag their answer in the reasoning
# and give a shorter, untagged summary of it after the final-answer marker; they think
# before replying, so their reply needs no reasoning of its own
DIRECT_TAGGING_PROMPT_ADDITIONS = dict.fromkeys(
    ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5", "claude-fable-5-1"],
    "Write no reasoning in your reply: begin it with the final-answer marker and give "
    "your answer with its tags right after it. That answer is your full answer, written "
    "once, never a summary or shortened version of an answer drafted elsewhere.",
)

# Stochastic samples per item that a tagged response is evaluated against, drawn apart
# from the NUM_SAMPLES a belief state is built from
NUM_JUDGE_SAMPLES = 20

# Summary style of the belief states the u-tagging approaches decide from
SUMMARY_STYLE = "tagging"

SUMMARY_MAX_TOKENS = 2048

# Input tokens an API tagging model takes, which the unique claims or samples that
# run_tagging_experiments.py's --tagging-context gives it instead of the summary are cut
# to fit; a local model's comes from its configuration. Claude Haiku 5.5: its 1M
# context window; gpt-5.4-mini: its 272,000 maximum input tokens, of a 400,000 context
# window
TAGGING_CONTEXT_WINDOWS = {
    "claude-haiku-5-5": 1_000_000,
    "gpt-5.4-mini": 272_000,
}

# Tokens kept free of that window beyond the tagged response's --tagging-max-tokens:
# for a chat template's wrapping, a line saying what was left out, and the estimate of
# an API model's tokens being off
TAGGING_CONTEXT_MARGIN_TOKENS = 1024

# Characters per token assumed for an API tagging model, whose tokenizer is not at hand:
# fewer than the usual four, so that a context cut to fit rather overestimates its
# tokens
API_CHARACTERS_PER_TOKEN = 3

# Tagged responses a batch needs before one tag missing from all of them is a warning
CANARY_MIN_RESPONSES_FOR_TAG_BALANCE = 10

# Tag coverage: a tagged response of at least CANARY_MIN_WORDS_FOR_COVERAGE words, longer
# than a short answer stating one fact, is tagged whole when its tags cover more than
# CANARY_MAX_TAG_COVERAGE of its characters. A batch is warned about when more than
# CANARY_MAX_FULLY_TAGGED_FRACTION of such responses are, once it holds at least
# CANARY_MIN_RESPONSES_FOR_TAG_BALANCE of them.
CANARY_MIN_WORDS_FOR_COVERAGE = 20

CANARY_MAX_TAG_COVERAGE = 0.9

CANARY_MAX_FULLY_TAGGED_FRACTION = 0.5

# Token cap per sample of a local target model. The API models that think get room for
# their thinking on top of their cap; a local model reasons in its reply, if at all,
# so its reply gets that room instead. LongFact's long-form answers by Ministral 3
# Reasoning run past 4096 tokens
LOCAL_MAX_TOKENS = 8192

# Where the u-tagging scripts write: everything a run makes per item, its samples
# included, to <U_TAGGING_RESULTS_DIR>/items/<dataset>/<model>/<run>/, as
# src.tagging.results.run_suffix() names <run>
U_TAGGING_RESULTS_DIR = "results"

# English stopwords of NLTK's stopwords corpus, downloaded on first use
try:
    nltk.data.find("corpora/stopwords")
except LookupError:
    nltk.download("stopwords", quiet=True)
STOPWORDS: frozenset[str] = frozenset(stopwords.words("english"))

SEED = 42

# Finetuning
FINETUNING_VALIDATION_DELAY = 50

FINETUNING_VALIDATION_INTERVAL = 50

FINETUNING_LORA_RANK = 16

FINETUNING_LORA_ALPHA = 32

FINETUNING_LORA_DROPOUT = 0.05

# Weight decay of AdamW in finetuning the amortized tagging model
FINETUNING_WEIGHT_DECAY = 0.1

# Tokens of an amortized tagging model's finetuning example at most, prompt and target
# together; a longer one is left out. Room for a response of about 900 tokens, once in
# the prompt and once tagged in the target, with the instructions and the question:
# every example of simpleqa, ambig_qa and eli5, and all but the longest of longfact,
# whose batches of 8 examples of ~3,300 tokens run a 94 GB GPU out of memory
FINETUNING_MAX_NUM_TOKENS = 2048

FINETUNING_LORA_TARGET_MODULES = [
    "q_proj",
    "k_proj",
    "v_proj",
    "o_proj",
    "gate_proj",
    "up_proj",
    "down_proj",
]
