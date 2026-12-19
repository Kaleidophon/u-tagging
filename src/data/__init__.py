"""
Data loading module of the u-tagging experiments.

Provides a unified interface for downloading and formatting datasets from the
HuggingFace Hub. Use load() to retrieve a list of DatasetItems by identifier.
Add new datasets by implementing DatasetAdapter and registering with @register.
"""

# PROJECT
from .base import DatasetItem, DatasetAdapter
from .registry import load, register, REGISTRY
from .items_file import load_from_file
from . import adapters  # noqa: F401 — triggers adapter registration

__all__ = [
    "DatasetItem",
    "DatasetAdapter",
    "load",
    "load_from_file",
    "register",
    "REGISTRY",
    "adapters",
]
