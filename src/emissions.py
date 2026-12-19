"""
Emissions tracking for one script run, covering local models and commercial APIs.

track_emissions() wraps a run. codecarbon measures the energy this machine draws while
the run lasts, which is what the local HuggingFace models cost, and converts it to
emissions with the energy mix of the country named by EMISSIONS_COUNTRY_ISO_CODE in
secret.py. EcoLogits patches the Anthropic and OpenAI SDKs so that every response
carries an impact estimate, derived from the model, its output tokens and the request
latency; the API clients hand each response to record_api_impacts(), which adds it up
per model. A Gemini response is estimated by record_api_impacts() itself, with the
same EcoLogits model: the patch EcoLogits has for the Google GenAI SDK raises on a
response without output tokens. Since providers do not publish their models' architectures, an API
estimate is a range rather than a number.

Each run that called a model appends one line to <output_dir>/emissions.jsonl
holding the command, the local measurement, the API estimate per model and the total
of both. The local clients hand each generation pass to record_local_call(), which
counts them; a run without a local pass and without an API request, one that found
everything it needed cached, appends nothing.
"""

# STD
from contextlib import contextmanager
from datetime import datetime
import json
import os
import sys
import threading

# EXT
from codecarbon import OfflineEmissionsTracker
from ecologits import EcoLogits
from ecologits.tracers.utils import llm_impacts

# PROJECT
from . import defaults
from .api_keys import import_secrets

# Impact of the API requests made so far, keyed by "<provider>/<model identifier>".
# Requests are dispatched from a thread pool, hence the lock.
_API_IMPACTS: dict[str, dict[str, float]] = {}
_API_IMPACTS_LOCK = threading.Lock()
# Generation passes the local models have run so far, guarded by the same lock
_NUM_LOCAL_CALLS = 0


def record_local_call() -> None:
    """Count one generation pass of a local model towards the run.

    Returns
    -------
    None
    """
    global _NUM_LOCAL_CALLS
    with _API_IMPACTS_LOCK:
        _NUM_LOCAL_CALLS += 1


def record_api_impacts(
    provider: str, model_identifier: str, response, latency_ms: float | None = None
) -> None:
    """Add the impact EcoLogits estimated for one API response to the run's total.

    A response has no estimate outside of track_emissions(), or when EcoLogits does
    not know the model; it then counts as a request but not as an estimated one.

    Parameters
    ----------
    provider: str
        Provider that served the request: "anthropic", "openai" or "gemini".
    model_identifier: str
        Model that served the request.
    response: Message | ChatCompletion | GenerateContentResponse
        Response of the provider's SDK call, carrying ``impacts`` when EcoLogits
        estimated it.
    latency_ms: float | None
        Milliseconds the request took, which the estimate of a Gemini response is
        derived from. The other providers' responses come with their estimate.

    Returns
    -------
    None
    """
    impacts = getattr(response, "impacts", None)
    # Only within track_emissions(), which is what names EcoLogits its providers
    if provider == "gemini" and EcoLogits.config.providers:
        # A response without a candidate (a blocked prompt) or without text (a turn
        # spent on thinking) reports no output tokens
        usage = response.usage_metadata
        impacts = llm_impacts(
            provider="google_genai",
            model_name=model_identifier,
            output_token_count=(
                (usage.candidates_token_count or 0) + (usage.thoughts_token_count or 0)
                if usage is not None
                else 0
            ),
            request_latency=latency_ms / 1000,
            electricity_mix_zone=EcoLogits.config.electricity_mix_zone,
        )
    with _API_IMPACTS_LOCK:
        totals = _API_IMPACTS.setdefault(
            f"{provider}/{model_identifier}",
            {
                "num_requests": 0,
                "num_estimated_requests": 0,
                "energy_kwh_min": 0.0,
                "energy_kwh_max": 0.0,
                "emissions_kg_min": 0.0,
                "emissions_kg_max": 0.0,
            },
        )
        totals["num_requests"] += 1
        if impacts is None or impacts.energy is None or impacts.gwp is None:
            return

        totals["num_estimated_requests"] += 1
        # A value is a RangeValue with min/max, or a plain float when the model's
        # architecture is known exactly
        for key, value in (
            ("energy_kwh", impacts.energy.value),
            ("emissions_kg", impacts.gwp.value),
        ):
            totals[f"{key}_min"] += getattr(value, "min", value)
            totals[f"{key}_max"] += getattr(value, "max", value)


@contextmanager
def track_emissions(output_dir: str = defaults.shared.EMISSIONS_DIR):
    """Track the emissions of the enclosed run and append them to emissions.jsonl.

    The record is written even when the run is interrupted or fails, since the
    emissions were caused either way, but not when the run called no model, local or
    API.

    Parameters
    ----------
    output_dir: str
        Directory holding emissions.jsonl, one line per run.

    Returns
    -------
    Iterator[None]
        Context manager around the run to track.
    """
    EcoLogits.init(providers=["anthropic", "openai"])
    tracker = OfflineEmissionsTracker(
        country_iso_code=import_secrets()["EMISSIONS_COUNTRY_ISO_CODE"],
        project_name=os.path.basename(sys.argv[0]),
        save_to_file=False,
        log_level="error",
    )
    tracker.start()
    try:
        yield
    finally:
        tracker.stop()
        local = tracker.final_emissions_data
        with _API_IMPACTS_LOCK:
            api = {model: dict(totals) for model, totals in _API_IMPACTS.items()}
            num_local_calls = _NUM_LOCAL_CALLS
        # Returning from here would swallow an exception the run raised, hence the
        # branches
        if not api and not num_local_calls:
            print("Emissions: no model was called, so none are logged.")
        else:
            record = {
                "command": sys.argv,
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "duration_seconds": local.duration,
                "local": {
                    "energy_kwh": local.energy_consumed,
                    "emissions_kg": local.emissions,
                    "cpu_energy_kwh": local.cpu_energy,
                    "gpu_energy_kwh": local.gpu_energy,
                    "ram_energy_kwh": local.ram_energy,
                    "country": local.country_name,
                    "num_calls": num_local_calls,
                },
                "api": api,
                "total_emissions_kg_min": local.emissions
                + sum(totals["emissions_kg_min"] for totals in api.values()),
                "total_emissions_kg_max": local.emissions
                + sum(totals["emissions_kg_max"] for totals in api.values()),
            }
            os.makedirs(output_dir, exist_ok=True)
            path = os.path.join(output_dir, "emissions.jsonl")
            with open(path, "a") as f:
                f.write(json.dumps(record) + "\n")

            print(
                f"Emissions: {record['total_emissions_kg_min'] * 1000:.2f}-"
                f"{record['total_emissions_kg_max'] * 1000:.2f} gCO2eq "
                f"(local {local.emissions * 1000:.2f} g, rest API). Appended to '{path}'."
            )
