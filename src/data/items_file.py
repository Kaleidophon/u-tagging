"""
Load experiment items directly from a JSONL file instead of a registered dataset.

This supports running an experiment over a hand-curated set of items — typically
mixed together from several datasets by a separate script. Each line is one item.
Blank lines and lines beginning with '#' are skipped, so items can be commented
out during manual editing without deleting them.

Line schema (one JSON object per line):
    query     (str,        required)  — the prompt fed to the model
    gold      (list[str],  required)  — reference answer(s)
    dataset   (str,        required)  — original dataset identifier
    id        (str,        optional)  — stable handle for the item
    task_type (str,        optional)  — overrides the registry lookup for `dataset`
    metadata  (dict,       optional)  — free-form extra fields

The promoted provenance fields (dataset, task_type, id) are folded back into
DatasetItem.metadata so downstream code treats file-loaded items identically to
registry-loaded ones. `task_type` is looked up from the adapter registry by
`dataset`; an explicit per-item `task_type` overrides that (and is required for
datasets that are not registered).
"""

# STD
import json

# PROJECT
from .base import DatasetItem
from .registry import REGISTRY


def load_from_file(
    path: str,
    max_items: int | None = None,
) -> list[DatasetItem]:
    """Load a list of DatasetItems from a JSONL items file.

    Parameters
    ----------
    path: str
        JSONL items file to read.
    max_items: int | None
        Stop after this many items. None reads all of them.

    Returns
    -------
    list[DatasetItem]
        The items in file order.
    """
    items: list[DatasetItem] = []

    with open(path) as f:
        for lineno, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue

            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{lineno}: invalid JSON ({e})") from e

            missing = [k for k in ("query", "gold", "dataset") if k not in row]
            if missing:
                raise ValueError(
                    f"{path}:{lineno}: missing required field(s): {', '.join(missing)}"
                )
            if not isinstance(row["gold"], list):
                raise ValueError(
                    f"{path}:{lineno}: 'gold' must be a list of strings, "
                    f"got {type(row['gold']).__name__}"
                )

            dataset = row["dataset"]
            task_type = row.get("task_type")
            if task_type is None:
                adapter = REGISTRY.get(dataset)
                if adapter is None:
                    raise ValueError(
                        f"{path}:{lineno}: dataset '{dataset}' is not registered and no "
                        f"explicit 'task_type' was given. Provide a 'task_type' field or "
                        f"register the dataset. Available: {list(REGISTRY)}"
                    )
                task_type = adapter.task_type

            items.append(
                DatasetItem(
                    query=row["query"],
                    gold=row["gold"],
                    metadata={
                        "dataset": dataset,
                        "task_type": task_type,
                        "id": row.get("id"),
                        **row.get("metadata", {}),
                    },
                )
            )

            if max_items is not None and len(items) >= max_items:
                break

    return items
