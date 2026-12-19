"""
Base types for the data module.

DatasetItem is the unified output format produced by every adapter.
DatasetAdapter is the abstract base class all adapters must implement.
"""

# STD
from abc import ABC, abstractmethod

# EXT
from pydantic import BaseModel


class DatasetItem(BaseModel):
    query: str
    gold: list[str]  # always a list — QA datasets can have multiple valid
    # answers; instruction datasets use a single-element list
    metadata: dict = {}


class DatasetAdapter(ABC):
    dataset_id: str  # HuggingFace repo identifier, e.g. "trivia_qa"
    task_type: str  # "short_form_qa" or "long_form_qa"

    @abstractmethod
    def load(
        self,
        split: str,
        max_items: int | None = None,
        subset: str | None = None,
    ) -> list[DatasetItem]:
        """Load a split into DatasetItems.

        ``subset`` selects a HuggingFace config where the dataset has several (e.g. an
        MMLU subject, a TriviaQA variant, AmbigQA's light/full). Adapters for datasets
        without configs do not accept it.
        """
        ...
