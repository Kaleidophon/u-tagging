"""
How the u-tagging experiments name and show their results.

run_tagging_experiments.py writes the tagged and scored responses of every approach
to files named by approach_file_stem(); present_tagging_results.py, the ablations and
estimate_tagging_latencies.py read them back by the same names. The tables and figures
of all of them, and those of the study analysis, show the datasets, target models and
approaches under the names and in the font sizes below. Which model made each step of
a results line, and the tokens of a local model's texts, are read the same way by all
of them. A run's directory, and the files of its tables, examples and caches, carry
the suffix of run_suffix() only when the run's settings differ from the defaults.
"""

# STD
import glob
import os

# PROJECT
from .. import defaults

# Test datasets, in the order the tables and figures show them, by identifier and by
# the name they are shown with
DATASETS = {
    "simpleqa": "SimpleQA",
    "ambig_qa": "AmbigQA",
    "longfact": "LongFact",
    "eli5": "ELI5",
}
# Names the tables show the target models by, as the content of a \makecell, with
# "\\" for a line break; a model not listed is shown by its identifier
TABLE_MODEL_NAMES = {
    "gpt-5.4-mini": r"GPT 5.4-\\mini",
    "claude-haiku-5-5": r"Claude\\Haiku 5.5",
    "Qwen_Qwen3.5-9B": "Qwen-3.5",
    "mistralai_Ministral-3-8B-Reasoning-2512": "Ministral-3",
}
# Approaches of the tables, in their order, by their name in METHOD_STEPS and the files'
# names of approach_file_stem(), and by the name they are shown with. "amortized" is
# the student trained on the target model's own Faithful (choice) tags of the dataset
METHODS = {
    "direct": "Direct",
    "self_reflection": "Self-Reflection",
    "sample_ngram": "$n$-gram",
    "u_tagging": "Faithful (free-form)",
    "u_choice": "Faithful (choice)",
    "amortized": "Faithful (amortized)",
}
# Student model of the amortized approach, as its files name it
AMORTIZED_STUDENT = "Qwen_Qwen3.5-9B"
# Provider of an API model, by the start of its identifier; a model matching none is a
# local one
MODEL_PROVIDERS = (("claude", "anthropic"), ("gpt", "openai"), ("gemini", "gemini"))
# Per step of a results line's "latencies_ms", the fields of the line that may name the
# model whose call the step is, the first present one naming it: a u_choice line
# without "candidate_claims_model_identifier" had its claims listed by the claim
# extraction model
STEP_MODEL_FIELDS = {
    "candidate_response": ("target_model_identifier",),
    "samples": ("target_model_identifier",),
    "claim_extraction": ("extraction_model_identifier",),
    "summary": ("summary_model_identifier",),
    "candidate_claims": (
        "candidate_claims_model_identifier",
        "extraction_model_identifier",
    ),
    "tagging": ("tagging_model_identifier",),
}
# The tokenizers of the local models count_tokens() has loaded, by model
_TOKENIZERS = {}
# Font sizes of the figures in the paper: axis labels, tick labels and legends
LABEL_FONT_SIZE = 20
TICK_FONT_SIZE = 17
LEGEND_FONT_SIZE = 18


def run_suffix(temperature: float, num_samples: int) -> str:
    """Suffix of a run's directory name after its split, and of the files named after it.

    Parameters
    ----------
    temperature: float
        Sampling temperature of the run.
    num_samples: int
        Stochastic samples per item of the run.

    Returns
    -------
    str
        "" for a run with defaults.shared.TEMPERATURE and defaults.shared.NUM_SAMPLES,
        "_temperature_<t>_num_samples_<n>" otherwise.
    """
    if (
        temperature == defaults.shared.TEMPERATURE
        and num_samples == defaults.shared.NUM_SAMPLES
    ):
        return ""
    return f"_temperature_{temperature:g}_num_samples_{num_samples}"


def sibling_run_dirs(model_dir: str, split: str, temperature: float) -> list[str]:
    """Directories of the runs of a split that differ from each other in their number of
    samples alone, whose caches a run with another number of samples reuses.

    Parameters
    ----------
    model_dir: str
        Directory of a target model's runs on a dataset.
    split: str
        Split of the runs.
    temperature: float
        Sampling temperature of the runs.

    Returns
    -------
    list[str]
        The runs' directories that exist, the one with the default number of samples
        included when the temperature is the default one.
    """
    run_dirs = glob.glob(
        os.path.join(model_dir, f"{split}_temperature_{temperature:g}_num_samples_*")
    )
    if temperature == defaults.shared.TEMPERATURE and os.path.isdir(
        os.path.join(model_dir, split)
    ):
        run_dirs.append(os.path.join(model_dir, split))
    return run_dirs


def provider_of(model_identifier: str | None) -> str | None:
    """The provider serving a model.

    Parameters
    ----------
    model_identifier: str | None
        Model, as the results name it; None for a step no model ran.

    Returns
    -------
    str | None
        "anthropic", "openai" or "gemini" for an API model, "huggingface" for a local
        one, None for no model.
    """
    if model_identifier is None:
        return None
    return next(
        (
            provider
            for prefix, provider in MODEL_PROVIDERS
            if model_identifier.startswith(prefix)
        ),
        "huggingface",
    )


def step_model(record: dict, step: str) -> str | None:
    """The model whose call a step of a results line is.

    Parameters
    ----------
    record: dict
        Results line.
    step: str
        Step of the line's "latencies_ms".

    Returns
    -------
    str | None
        The model the first of the step's STEP_MODEL_FIELDS present in the line names;
        None when none is.
    """
    return next(
        (record[field] for field in STEP_MODEL_FIELDS[step] if record.get(field)),
        None,
    )


def count_tokens(model_identifier: str | None, texts: list[str]) -> int | None:
    """The tokens of texts as a local model's own tokenizer counts them.

    Parameters
    ----------
    model_identifier: str | None
        Model whose tokenizer counts, a Hugging Face identifier.
    texts: list[str]
        Texts to count, without special tokens.

    Returns
    -------
    int | None
        The tokens of all of them together; None for an API model or no model, whose
        tokenizer is not at hand and whose calls report their usage instead.
    """
    if provider_of(model_identifier=model_identifier) != "huggingface":
        return None
    if model_identifier not in _TOKENIZERS:
        # Imported here as transformers is heavy, and most readers of the results
        # never count a local model's tokens
        from transformers import AutoTokenizer

        _TOKENIZERS[model_identifier] = AutoTokenizer.from_pretrained(model_identifier)
    tokenizer = _TOKENIZERS[model_identifier]
    return sum(len(tokenizer.encode(text, add_special_tokens=False)) for text in texts)


def plain_name(name: str) -> str:
    """A name as the tables show it, without its LaTeX line breaks and math.

    Parameters
    ----------
    name: str
        Name as the table shows it.

    Returns
    -------
    str
        The name as plain text, an arrow for an up-arrow and a subscript after an
        underscore, as "F_1↑".
    """
    return (
        name.replace("-\\\\", "-")
        .replace("\\\\", " ")
        .replace("$", "")
        .replace(r"\uparrow", "↑")
        .replace(r"\text{", "")
        .replace("}", "")
    )


# Names the figures show the target models by: those of the tables, as plain text
MODEL_NAMES = {
    model: plain_name(name=name) for model, name in TABLE_MODEL_NAMES.items()
}


def approach_file_stem(
    method: str,
    model: str,
    summary_style: str,
    train_datasets: tuple[str, ...] = (),
    student: str = AMORTIZED_STUDENT,
) -> str:
    """Name of an approach's tagged and scored files in a run, without the extension.

    A baseline's files carry its name. U-tagging's carry the tagging model's and the
    summary style's, or with a tagging context other than the summary, the context's;
    u_choice's the same with "_choice". The amortized approach's carry the student's,
    the tagging model's and the datasets the student was trained on.

    Parameters
    ----------
    method: str
        The approach: "direct", "self_reflection" or "sample_ngram"; "u_tagging" or
        "u_choice", deciding from the summary; "u_tagging_<context>" or
        "u_choice_<context>", deciding from another context, "samples" or "claims"; or
        "amortized".
    model: str
        The tagging model, "/" replaced by "_"; the target model when it tags its own
        responses.
    summary_style: str
        Summary style of the belief states the approach decides from.
    train_datasets: tuple[str, ...]
        Datasets the amortized student was trained on. Only for "amortized".
    student: str
        The amortized student, "/" replaced by "_". Only for "amortized".

    Returns
    -------
    str
        The name of the files.
    """
    if method == "amortized":
        return (
            f"{student}_amortized_{model}_{'+'.join(sorted(train_datasets))}_"
            f"{summary_style}"
        )
    for approach, suffix in (("u_tagging", ""), ("u_choice", "_choice")):
        if method == approach:
            return f"{model}_{summary_style}{suffix}"
        if method.startswith(f"{approach}_"):
            return f"{model}_context_{method.removeprefix(f'{approach}_')}{suffix}"

    return method
