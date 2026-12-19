"""
Adapter for the SimpleQA dataset (basicv8vc/SimpleQA).

Query: a short factuality question ("problem").
Gold: the single reference answer.
Splits available: test.
HuggingFace repo: basicv8vc/SimpleQA

SimpleQA is OpenAI's short-form factuality benchmark spanning diverse topics; each
row carries a JSON ``metadata`` string with the topic and answer type.
"""

# STD
import ast
import json

# EXT
from datasets import load_dataset as hf_load_dataset

# PROJECT
from ..base import DatasetItem, DatasetAdapter
from ..registry import register


def _parse_metadata(raw) -> dict:
    """``metadata`` is stored as a JSON/py-literal string — parse it, best effort."""
    if isinstance(raw, dict):
        return raw
    for parse in (json.loads, ast.literal_eval):
        try:
            parsed = parse(raw)
            if isinstance(parsed, dict):
                return parsed
        except (ValueError, SyntaxError, TypeError):
            continue
    return {}


@register
class SimpleQAAdapter(DatasetAdapter):
    dataset_id = "simpleqa"
    task_type = "short_form_qa"

    def load(
        self, split: str = "test", max_items: int | None = None
    ) -> list[DatasetItem]:
        ds = hf_load_dataset("basicv8vc/SimpleQA", split=split)
        if max_items is not None:
            ds = ds.select(range(min(max_items, len(ds))))
        items = []
        for row in ds:
            meta = _parse_metadata(row.get("metadata"))
            items.append(
                DatasetItem(
                    query=row["problem"],
                    gold=[row["answer"]],
                    metadata={
                        "topic": meta.get("topic"),
                        "answer_type": meta.get("answer_type"),
                        "dataset": self.dataset_id,
                        "split": split,
                    },
                )
            )
        return items
