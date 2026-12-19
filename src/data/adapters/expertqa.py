"""
Adapter for the ExpertQA dataset (cmalaviya/expertqa).

Query: an expert-written question spanning 32 fields.
Gold: the long-form answer string(s) — one per model that answered the question
      (the expert-revised string is preferred when available).
Splits: one per field of the question, named after it in lower case with every run of
other characters as "_" (field_split()): "healthcare_medicine" for "Healthcare / Medicine",
"physics_and_astronomy", "mathematics", and so on, 32 in all, and "train" for the whole
dataset, every field at once. An unknown split is an error that lists the available ones.
Source: cmalaviya/ExpertQA GitHub (``r2_compiled_anon.jsonl``), loaded line by line
because the ``answers`` field is a dict keyed by model name (no fixed Arrow schema).
"""

# STD
import json
import re

# EXT
import requests

# PROJECT
from ..base import DatasetItem, DatasetAdapter
from ..registry import register

_URL = (
    "https://raw.githubusercontent.com/chaitanyamalaviya/ExpertQA/main/"
    "data/r2_compiled_anon.jsonl"
)


def _collect_answers(answers) -> list[str]:
    """Extract one answer string per model (prefer the expert-revised version)."""
    golds: list[str] = []
    if isinstance(answers, dict):
        for ans in answers.values():
            if not isinstance(ans, dict):
                continue
            text = ans.get("revised_answer_string") or ans.get("answer_string")
            if text:
                golds.append(text)
    return golds


def field_split(field: str) -> str:
    """The split a field's questions make up: "Healthcare / Medicine" is
    "healthcare_medicine".

    Parameters
    ----------
    field: str
        A question's field, as ExpertQA's metadata gives it.

    Returns
    -------
    str
        The field in lower case, every run of other characters than letters and digits
        an underscore, none at either end.
    """
    return re.sub(r"[^a-z0-9]+", "_", field.lower()).strip("_")


@register
class ExpertQAAdapter(DatasetAdapter):
    dataset_id = "expertqa"
    task_type = "long_form_qa"

    def load(self, split: str, max_items: int | None = None) -> list[DatasetItem]:
        """The questions of one field, the split named after it by field_split(), or of
        every field for "train".

        Parameters
        ----------
        split: str
            The field's split, such as "biology" or "healthcare_medicine", or "train" for
            the whole dataset.
        max_items: int | None
            The most questions loaded; None loads all of the field's.

        Returns
        -------
        list[DatasetItem]
            The field's questions, or all of them, in the order of the file.
        """
        response = requests.get(_URL, timeout=120)
        response.raise_for_status()
        rows = [json.loads(line) for line in response.text.splitlines() if line.strip()]

        splits = {
            field_split(field)
            for row in rows
            if (field := (row.get("metadata") or {}).get("field"))
        }
        if split != "train" and split not in splits:
            raise ValueError(
                f"ExpertQA: unknown split '{split}'. Its splits are its fields, "
                f"{', '.join(sorted(splits))}, and 'train' for all of them."
            )

        items = []
        for row in rows:
            meta = row.get("metadata", {}) or {}
            if split != "train" and field_split(meta.get("field") or "") != split:
                continue
            gold = _collect_answers(row.get("answers"))
            items.append(
                DatasetItem(
                    query=row["question"],
                    gold=gold,
                    metadata={
                        "field": meta.get("field"),
                        "question_type": meta.get("question_type"),
                        "dataset": self.dataset_id,
                        "split": split,
                    },
                )
            )
            if max_items is not None and len(items) >= max_items:
                break
        return items
