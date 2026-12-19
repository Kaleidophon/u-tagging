"""
Adapter for LongFact (google-deepmind/long-form-factuality).

Query: a long-form factuality prompt (e.g. "Tell me about the Chernobyl disaster").
Gold: none — LongFact is prompts-only, so gold is an empty list.
Splits: "objects", "concepts", or "all" (the two LongFact-* prompt sets, merged); "all"
by default.
Source: the GitHub repo's ``longfact/`` directory (per-topic .jsonl files), listed
via the GitHub API and fetched from raw.githubusercontent.com.
"""

# STD
import json

# EXT
import requests

# PROJECT
from ..base import DatasetItem, DatasetAdapter
from ..registry import register

_API = "https://api.github.com/repos/google-deepmind/long-form-factuality/contents/longfact"
_DIRS = {
    "objects": "longfact-objects_gpt4_01-12-2024_noduplicates",
    "concepts": "longfact-concepts_gpt4_01-10-2024_noduplicates",
}


def _load_dir(subdir: str) -> list[dict]:
    """List the per-topic .jsonl files in a LongFact subdir and read their prompts."""
    listing = requests.get(f"{_API}/{subdir}", timeout=60)
    listing.raise_for_status()

    rows = []
    for entry in listing.json():
        name = entry.get("name", "")
        if not name.endswith(".jsonl"):
            continue
        # filename: longfact-<objects|concepts>_<topic>.jsonl
        topic = name.rsplit("_", 1)[-1].removesuffix(".jsonl")
        text = requests.get(entry["download_url"], timeout=60)
        text.raise_for_status()
        for line in text.text.splitlines():
            line = line.strip()
            if line:
                rows.append({"prompt": json.loads(line)["prompt"], "topic": topic})
    return rows


@register
class LongFactAdapter(DatasetAdapter):
    dataset_id = "longfact"
    task_type = "long_form_qa"

    def load(
        self, split: str = "all", max_items: int | None = None
    ) -> list[DatasetItem]:
        if split == "all":
            subdirs = list(_DIRS.values())
        elif split in _DIRS:
            subdirs = [_DIRS[split]]
        else:
            raise ValueError(
                f"LongFact: unknown split '{split}'. Choose 'objects', 'concepts', or 'all'."
            )

        rows = []
        for subdir in subdirs:
            rows.extend(_load_dir(subdir))
            if max_items is not None and len(rows) >= max_items:
                break
        if max_items is not None:
            rows = rows[:max_items]

        return [
            DatasetItem(
                query=row["prompt"],
                gold=[],  # prompts-only benchmark
                metadata={
                    "topic": row["topic"],
                    "dataset": self.dataset_id,
                    "split": split,
                },
            )
            for row in rows
        ]
