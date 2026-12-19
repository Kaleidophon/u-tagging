"""
The run log: every line the u-tagging study's data generation prints, kept and written
to a log file at the end of the run.

log_and_print() prints a line and keeps it; write_log() writes what was kept to the
run's log. create_u_tagging_study_data.py and src/mixture.py log through it.
"""

# STD
import os

# EXT
from tqdm import tqdm


# Everything log_and_print() has printed this run, kept in order for the run log that
# write_log() writes at the end
_LOG_LINES: list[str] = []


def log_and_print(message: str = "") -> None:
    """Print a line and keep it for the run log.

    Parameters
    ----------
    message: str
        Line to print and keep.

    Returns
    -------
    None
    """
    # Written through tqdm, so that a progress bar in flight is not broken up
    tqdm.write(message)
    _LOG_LINES.append(message)


def write_log(log_dir: str, config_stem: str, append: bool) -> str:
    """Write everything logged this run to <log_dir>/<config_stem>.log, and return it.

    One log per config. A run that rebuilds the mixture truncates it, so the log always
    describes the mixture currently on disk; a run that only reuses an existing mixture
    appends, since the screening record it would otherwise destroy still applies.

    Parameters
    ----------
    log_dir: str
        Directory the log goes in, created if missing.
    config_stem: str
        Config name, which names the log file.
    append: bool
        Append rather than truncate, so a run that only reuses earlier output does not
        destroy the record of how that output was made.

    Returns
    -------
    str
        Path written.
    """
    os.makedirs(log_dir, exist_ok=True)
    path = os.path.join(log_dir, f"{config_stem}.log")
    with open(path, "a" if append else "w") as f:
        f.write("\n".join(_LOG_LINES) + "\n")

    return path
