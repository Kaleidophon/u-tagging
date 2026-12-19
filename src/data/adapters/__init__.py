"""
Adapter implementations for the HuggingFace datasets of the u-tagging experiments:
SimpleQA, AmbigQA, LongFact and ELI5, and ExpertQA for the u-tagging study.

Importing this package triggers all @register decorators, populating the
registry. New adapters must be imported here to be discoverable.
"""

# PROJECT
from . import ambigqa, eli5, expertqa, longfact, simpleqa

__all__ = ["simpleqa", "ambigqa", "expertqa", "longfact", "eli5"]
