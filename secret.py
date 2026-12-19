"""
API keys and local settings, read by src/api_keys.py. Fill in the values; keep the
filled-in file out of git.

Only the keys of the providers a run uses are needed: the target and judge models'
providers (<PROVIDER>_API_KEY, the provider's name in capitals), TypeSafe for the Jev
judge, Hugging Face for gated models and pushing the amortized students, Weights &
Biases for logging the training of the students.
"""

# Anthropic
ANTHROPIC_API_KEY = ""

# OpenAI
OPENAI_API_KEY = ""

# Google
GEMINI_API_KEY = ""

# TypeSafe (Jev)
TYPESAFE_API_KEY = ""

# Hugging Face
HF_TOKEN = ""

# Weights & Biases
WANDB_API_KEY = ""
WANDB_PROJECT_NAME = ""
WANDB_ENTITY = ""

# 3-letter ISO code of the country whose energy mix local emissions are computed with
EMISSIONS_COUNTRY_ISO_CODE = ""
