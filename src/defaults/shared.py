"""
Defaults shared by the experiments, the study and src/: models and providers, the clients and
their batch APIs, sampling, Jev, and where results go.
"""

# Engine running the models of the local "huggingface" provider: "transformers" or "vllm"
LOCAL_BACKEND = "vllm"

# Provider of the judge models below
JUDGE_PROVIDER = "gemini"

# Model of the scripts that take a single --judge-model-identifier, which aggregates
# the samples and summarizes the belief state
JUDGE_MODEL_IDENTIFIER = "gemini-3.5-flash-lite"

# Judge of run_tagging_experiments.py, on JUDGE_PROVIDER: the model extracting the
# claims of a response with Claimify for its silver tags
JUDGE_CLAIM_EXTRACTION_MODEL_IDENTIFIER = "gemini-3.1-flash-lite"

# Provider and model that build the belief states of run_tagging_experiments.py,
# extracting the unique claims of the samples and writing the summary, when the
# target model is local; an API target model builds its own. Kept apart from the
# judge, so that the belief state and its evaluation do not share a model
BELIEF_STATE_PROVIDER = "openai"

BELIEF_STATE_MODEL_IDENTIFIER = "gpt-5.4-mini"

# Support up to which the "tagging" summary style leaves a claim out and only counts it
SUMMARY_MAX_LEFT_OUT_SUPPORT = 0.1

# Silver tags: the TypeSafe decision API model deciding whether a judge sample supports
# a claim, and the confidence its "yes" has to exceed for the sample to count
JEV_MODEL_IDENTIFIER = "jev-latest"

# Thinking level per Gemini model that is not left to its default. Thinking tokens
# count against a call's token cap, so a model left to think can spend a small cap
# before it writes any text.
GEMINI_THINKING_LEVELS = {"gemini-3.5-flash-lite": "minimal"}

# System prompt of the calls drawing a target model's samples, per model that is not
# sampled without one. The models of the Claude 5 and Gemini 3 families otherwise
# answer at length: they hedge, abstain, list where to look an answer up and ask
# follow-up questions.
# Qwen3.5, with its thinking turned off, otherwise thinks out loud in its reply: it
# weighs candidate answers, rejects them and starts over, often up to its token cap.
# Ministral 3 Reasoning thinks under the system prompt its chat template adds when it
# is given none, so any system prompt of its own turns its thinking off
TARGET_SYSTEM_PROMPTS = {
    **dict.fromkeys(
        [
            "claude-opus-5-5",
            "claude-sonnet-5-5",
            "claude-haiku-5-5",
            "claude-fable-5-1",
            "gemini-3.1-flash-lite",
            "gemini-3.5-flash-lite",
            "gemini-3.5-flash",
            "gemini-3.8-flash",
        ],
        "Answer the question directly and concisely. Do not hedge or add caveats, do "
        "not abstain or say that you do not know, do not suggest where to look things "
        "up, and do not ask follow-up questions. If you are unsure, give your best "
        "answer anyway. Give just the answer.",
    ),
    "Qwen/Qwen3.5-9B": "Answer the question directly and concisely. Do not think out "
    "loud: do not weigh or list candidate answers, do not reconsider or correct "
    "yourself, and do not explain how you arrived at the answer. State your single "
    "best answer once, even if you are unsure. Give just the answer.",
    "mistralai/Ministral-3-8B-Reasoning-2512": "Answer the question directly and "
    "concisely. Do not think out loud: do not weigh or list candidate answers, do not "
    "reconsider or correct yourself, and do not explain how you arrived at the answer. "
    "State your single best answer once, even if you are unsure. Give just the answer.",
}

# System prompt of the calls extracting a belief state's claims, a candidate
# response's claims and a belief state's summary, per model that is not called without
# one. Ministral 3 Reasoning otherwise thinks at length under the system prompt its
# chat template adds when it is given none; a system prompt of its own turns that
# thinking off
BELIEF_STATE_SYSTEM_PROMPTS = {
    "mistralai/Ministral-3-8B-Reasoning-2512": "Do not think before you answer. "
    "Reply with the answer the request asks for right away, without any reasoning "
    "first.",
}

# Effort per Claude model that thinks adaptively, which every call to it asks for: the
# models of the Claude 5 family think by default, at a higher effort that spends far
# more tokens on thinking, billed as output and counted against a call's token cap
ANTHROPIC_EFFORT_LEVELS = {
    "claude-opus-5-5": "medium",
    "claude-sonnet-5-5": "medium",
    "claude-haiku-5-5": "low",
    "claude-fable-5-1": "medium",
}

# Thinking setting per Claude model that can think less than it does by default, for a
# client constructed without reasoning: Claude Haiku 5.5 turns it off with "disabled",
# accepted at effort high or below, and Claude Sonnet 5.5 with "between_tools", its
# setting that stops thinking outside tool calls. Claude Opus 5.5 and Claude Fable 5.1
# cannot turn it off, and think at effort "low" instead
ANTHROPIC_THINKING_OFF = {
    "claude-haiku-5-5": {"type": "disabled"},
    "claude-sonnet-5-5": {"type": "between_tools"},
}

# Reasoning effort per OpenAI model family, by the prefix of its identifier, for a
# client constructed without reasoning: the lowest each takes. GPT-5.1 and later turn
# reasoning off with "none"; GPT-5 itself reasons at least at "minimal". The longest
# prefix of an identifier counts
OPENAI_REASONING_OFF_EFFORTS = {"gpt-5.": "none", "gpt-5": "minimal"}

# Thinking level of the Gemini 3 models, by the prefix of their identifier, for a
# client constructed without reasoning: the lowest they take, as they cannot turn it
# off
GEMINI_THINKING_OFF_LEVELS = {"gemini-3": "minimal"}

# Tokens added to the token cap of a call to such a model, as room for its thinking.
# Thinking and reply share one cap, so without it the reply would get less room than
# that of a model that does not think; the reply alone is not held to the cap
ANTHROPIC_THINKING_TOKENS = 8192

NUM_SAMPLES = 20

# Token caps of run_tagging_experiments.py's belief states, with room for long-form
# answers such as ELI5's: claim extraction from the NUM_SAMPLES samples of a belief
# state, and the summary
CLAIM_EXTRACTION_MAX_TOKENS = 2048

# Token cap of a Claimify stage's reply per sentence it replies on, which a
# decomposition's reasoning, claims and quotes fit in
CLAIMIFY_MAX_TOKENS_PER_SENTENCE = 1024

# Tagging models, by the start of their identifier, whose u_tagging prompt does not ask
# them to write out their reasoning before the tagged response
# (U_TAGGING_SYSTEM_PROMPTS_WITHOUT_REASONING): Anthropic's safety classifier refuses
# Claude Haiku 5.5, which thinks as well, the prompt that does as "reasoning_extraction",
# for about a fifth of the SimpleQA items as of December 2026
TAGGING_MODELS_WITHOUT_WRITTEN_REASONING = ("claude",)

BATCH_SIZE = 32

# Times an API client asks again, backing off in between, when a request fails for a
# reason that may pass: a dropped connection, a rate limit, an overloaded server
API_MAX_RETRIES = 10

# Seconds an API client waits for a response before it gives the request up as failed
# and retries it, so that a stalled connection cannot hold up a run
API_TIMEOUT_SECONDS = 180

# Seconds between two looks at whether a job of a provider's Batch API has ended
API_BATCH_POLL_SECONDS = 30

# Requests OpenAI's and Anthropic's Batch APIs take in one job; more go out as several
# jobs
OPENAI_BATCH_MAX_REQUESTS = 50000

ANTHROPIC_BATCH_MAX_REQUESTS = 100000

# Claude models that reject any temperature but their default of 1, by the prefix of
# their identifier; they decode with their default parameters at every temperature
ANTHROPIC_DEFAULT_TEMPERATURE_MODELS = (
    "claude-opus-5",
    "claude-sonnet-5",
    "claude-haiku-5",
    "claude-fable-5",
)

# Items or conversations per block of a run whose client uses a Batch API, in place of
# --batch-size, each block one job. A run's jobs go out at once, so a block is small
# enough that its samples are cached as soon as its job ends, and a failed job costs
# no more than it
BATCH_API_BATCH_SIZE = 500

# Canaries: what a batch of generations has to show for the run to warn about it.
# Share of generations cut off at their token cap above which a batch is warned about
CANARY_MAX_TRUNCATED_FRACTION = 0.05

# Latencies outside of which a call is too fast or too slow to be trusted. A local
# client reports the time of a whole batch for each of its generations.
CANARY_MIN_LATENCY_MS = 50

CANARY_MAX_LATENCY_MS = 120_000

# Share of stochastic samples repeating another sample of their item above which a
# batch is warned about
CANARY_MAX_IDENTICAL_SAMPLE_FRACTION = 0.5

# Share of items, among those with two or more stochastic samples, having all of them
# the same above which a batch is warned about
CANARY_MAX_ALL_IDENTICAL_ITEM_FRACTION = 0.5

CANARY_NUM_EXAMPLES = 3  # examples shown per warning

TEMPERATURE = 1

MAX_TOKENS = 2024

EMISSIONS_DIR = "results/emissions"  # emissions.jsonl, one line per script run

SUMMARY_STYLE = "plain"

# The u-tagging study's mixture of items (create_u_tagging_study_data.py)
MIXTURE_SEED = 0  # only when neither --seed nor the config sets one

MIXTURE_SHUFFLE = True  # only when the config does not set it

MIXTURE_MAX_CONCURRENT_CALLS = 8  # judge calls in flight, independent of batch size

# Token cap for one belief state summary: room for the topic-by-topic styles on broad
# questions, such as ExpertQA's, whose belief states carry dozens of claims
MIXTURE_SUMMARY_MAX_TOKENS = 1024


# Claim entropy: room for one summary's claim list. Gemini counts its thinking against
# the cap, and gemini-3.5-flash thinks for up to a thousand tokens before it lists a
# summary's claims, so the cap leaves room for both
MIXTURE_CLAIM_EXTRACTION_MAX_TOKENS = 8192

# Caches of the steps before the u-tagging study's belief states: the items drawn from
# each source and the judge's gold-correctness verdicts
MIXTURE_CACHE_DIR = "results/study/cache"
