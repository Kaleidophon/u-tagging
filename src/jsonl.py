"""
Reading and writing the JSONL files the pipeline passes between its stages.

Every stage stores its records the same way — one JSON object per line — and two
shapes of file recur throughout: a plain list of records written whole, and a cache
appended to as a run measures things, so that a re-run pays only for what it has not
seen. ``read_cache()`` and a ``write_jsonl(..., mode="a")`` are what make a stage
resumable; ``read_jsonl()`` and ``write_jsonl()`` cover everything else.

A cache is read tolerantly on purpose: a run killed mid-write leaves a half-written
last line, and everything before it is still worth having.

A cached record is only worth reusing while whatever produced it is unchanged.
``fingerprint()`` condenses the prompts and settings a record depends on into a short
string to store with it and to make part of its key.
"""

# STD
from collections.abc import Callable
import hashlib
import json
import os
from typing import Any


def fingerprint(*parts: str) -> str:
    """Condense the texts a cached record depends on into a short identifier.

    Parameters
    ----------
    *parts: str
        Prompts, model names and other settings that went into the record, in a fixed
        order.

    Returns
    -------
    str
        Sixteen hex digits that change when any part does.
    """
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:16]


def read_jsonl(path: str) -> list[dict]:
    """Read a JSONL file as a list of records.

    Parameters
    ----------
    path: str
        File to read. Blank lines are skipped; a malformed line raises.

    Returns
    -------
    list[dict]
        The records, in file order.
    """
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(
    path: str, rows: list[dict], mode: str = "w", compact: bool = False
) -> None:
    """Write records to a JSONL file, one per line.

    The parent directory is created if it does not exist, so a caller never has to
    make it first.

    Parameters
    ----------
    path: str
        File to write.
    rows: list[dict]
        Records to serialise, one per line.
    mode: str
        "w" to replace the file, "a" to append to it. Appending is what keeps a cache
        usable after an interrupted run: each block reaches the OS before the next
        one starts.
    compact: bool
        Whether to write without spaces after separators, for files large enough that
        the difference is worth the loss in readability.

    Returns
    -------
    None
    """
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    separators = (",", ":") if compact else None
    with open(path, mode) as f:
        for row in rows:
            f.write(json.dumps(row, separators=separators) + "\n")


def read_cache(
    path: str,
    key: Callable[[dict], tuple],
    value: Callable[[dict], Any] = lambda record: record,
) -> dict:
    """Read a cache file as {key: value}, tolerating a half-written last line.

    Reading stops at the first unparseable line, which a run killed mid-write can
    leave behind; everything before it is still usable. A later record for the same
    key wins, so re-measuring something and appending it again takes effect.

    Parameters
    ----------
    path: str
        Cache file to read. A path that does not exist reads as an empty cache.
    key: Callable[[dict], tuple]
        What identifies a record, read off the record itself.
    value: Callable[[dict], Any]
        What to keep for that key. The default keeps the whole record.

    Returns
    -------
    dict
        The value cached under each key.
    """
    if not os.path.exists(path):
        return {}

    cached = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                break
            cached[key(record)] = value(record)

    return cached
