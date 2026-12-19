"""
Adapter for the AmbigQA dataset (sewon/ambig_qa, "light" config).

Query: an ambiguous factoid question (from NQ-open).
Gold: every acceptable answer across the disambiguations — union of the
      single-answer annotations and all answers of the multi-QA pairs.
Splits available: train, validation.
HuggingFace repo: sewon/ambig_qa

The ``annotations`` field is a columnar (Sequence-of-struct) structure with a
``type`` per annotation: ``singleAnswer`` uses ``answer`` (a list of strings), while
``multipleQAs`` uses ``qaPairs`` (each with its own ``answer`` list).
"""

# EXT
from datasets import load_dataset as hf_load_dataset

# PROJECT
from ..base import DatasetItem, DatasetAdapter
from ..registry import register


def _collect_answers(annotations: dict) -> list[str]:
    """Flatten all answer strings from the (columnar) annotations structure."""
    golds: list[str] = []
    types = annotations.get("type", []) if isinstance(annotations, dict) else []
    answer_lists = (
        annotations.get("answer", []) if isinstance(annotations, dict) else []
    )
    qapairs_list = (
        annotations.get("qaPairs", []) if isinstance(annotations, dict) else []
    )

    for i in range(len(types)):
        # singleAnswer: a flat list of acceptable answers
        if i < len(answer_lists) and answer_lists[i]:
            golds.extend(answer_lists[i])
        # multipleQAs: qaPairs[i]["answer"] is a list of per-question answer lists
        if i < len(qapairs_list) and qapairs_list[i]:
            for ans in qapairs_list[i].get("answer", []):
                golds.extend(ans)

    # De-duplicate, preserving order
    seen: set = set()
    unique = []
    for g in golds:
        if g not in seen:
            seen.add(g)
            unique.append(g)
    return unique


@register
class AmbigQAAdapter(DatasetAdapter):
    dataset_id = "ambig_qa"
    task_type = "short_form_qa"

    def load(
        self,
        split: str = "validation",
        max_items: int | None = None,
        subset: str | None = None,
    ) -> list[DatasetItem]:
        # subset selects the AmbigQA config: "light" (default) or "full".
        ds = hf_load_dataset("sewon/ambig_qa", subset or "light", split=split)
        if max_items is not None:
            ds = ds.select(range(min(max_items, len(ds))))
        items = []
        for row in ds:
            gold = _collect_answers(row.get("annotations", {}))
            if not gold:  # fall back to the original NQ-open answer
                gold = list(row.get("nq_answer", []))
            items.append(
                DatasetItem(
                    query=row["question"],
                    gold=gold,
                    metadata={
                        "id": row.get("id"),
                        "dataset": self.dataset_id,
                        "split": split,
                    },
                )
            )
        return items
