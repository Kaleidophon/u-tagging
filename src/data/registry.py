"""
Adapter registry and dataset loading factory.

Use the @register decorator in each adapter module to register the adapter.
Use load() in experiment code to retrieve a list of DatasetItems by identifier.
Adapters are imported in src/data/__init__.py to ensure registration runs at
import time.
"""

# PROJECT
from .base import DatasetAdapter, DatasetItem


REGISTRY: dict[str, type[DatasetAdapter]] = {}


def register(cls: type[DatasetAdapter]) -> type[DatasetAdapter]:
    """Class decorator that registers an adapter in REGISTRY by its dataset_id."""
    REGISTRY[cls.dataset_id] = cls
    return cls


def load(
    identifier: str,
    split: str = "test",
    max_items: int | None = None,
) -> list[DatasetItem]:
    """Load a dataset by identifier and return a list of DatasetItems."""
    if identifier not in REGISTRY:
        available = list(REGISTRY)
        raise ValueError(f"Unknown dataset: '{identifier}'. Available: {available}")
    return REGISTRY[identifier]().load(split=split, max_items=max_items)
