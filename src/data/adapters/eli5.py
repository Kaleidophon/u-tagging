"""
Adapter for the ELI5 question/answer pairs (sentence-transformers/eli5).

Query: the r/explainlikeimfive post title. Some are phrased as statements
("Stars and Visibility") rather than questions.
Gold: the community answers to that post — Reddit comments, so they are plausible
reference answers rather than curated ones.
Splits available: train only (325,475 pairs over 323,136 distinct questions).
HuggingFace repo: sentence-transformers/eli5
"""

# EXT
from datasets import load_dataset as hf_load_dataset

# PROJECT
from ..base import DatasetItem, DatasetAdapter
from ..registry import register


@register
class ELI5Adapter(DatasetAdapter):
    dataset_id = "eli5"
    task_type = "long_form_qa"

    def load(
        self, split: str = "train", max_items: int | None = None
    ) -> list[DatasetItem]:
        # "pair" is the repo's only config: one (question, answer) row per pair
        ds = hf_load_dataset("sentence-transformers/eli5", "pair", split=split)

        # A question can appear in several pairs, once per community answer. Group
        # those into a single item so that a query is never sampled twice — belief
        # states and gold lookups downstream are keyed by the query string.
        answers_by_question: dict[str, list[str]] = {}
        for question, answer in zip(ds["question"], ds["answer"]):
            answers_by_question.setdefault(question, []).append(answer)

        items = [
            DatasetItem(
                query=question,
                gold=answers,
                metadata={"dataset": self.dataset_id, "split": split},
            )
            for question, answers in answers_by_question.items()
        ]
        return items[:max_items] if max_items is not None else items
