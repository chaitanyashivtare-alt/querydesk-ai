"""Save and load embedding vectors as JSON, keyed by chunk ID.

The file also records which model made the vectors. A question must be
embedded with the same model, otherwise the distances mean nothing.
"""

from __future__ import annotations

import json
from pathlib import Path


def save_vectors(
    path: Path, model_name: str, chunk_ids: list[str], vectors: list[list[float]]
) -> None:
    if len(chunk_ids) != len(vectors):
        raise ValueError("chunk_ids and vectors must have the same length")
    data = {"model": model_name, "vectors": dict(zip(chunk_ids, vectors))}
    Path(path).write_text(json.dumps(data), encoding="utf-8")


def load_vectors(path: Path) -> tuple[str, dict[str, list[float]]]:
    """Return ``(model_name, {chunk_id: vector})``."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["model"], data["vectors"]
