"""Turn text into embedding vectors with a local model.

An embedding is a list of numbers that represents the meaning of a text.
Texts with similar meaning get vectors that point in similar directions.
The rest of the code only uses the Embedder interface, so the model can be
swapped without changing the search code.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, Sequence

from querydesk.ingestion.models import ChunkRecord


class Embedder(Protocol):
    query_prefix: str  # added in front of each question before embedding
    passage_prefix: str  # added in front of each textbook chunk before embedding

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def prefixes_for_model(model_name: str) -> tuple[str, str]:
    """Return ``(query_prefix, passage_prefix)`` for a model.

    The E5 family was trained with "query: " before questions and
    "passage: " before documents, and works best when they are used. The
    other models here take plain text.
    """
    if "e5" in model_name.lower():
        return "query: ", "passage: "
    return "", ""


class FastEmbedEmbedder:
    """A local embedding model run by fastembed (ONNX runtime, no PyTorch)."""

    def __init__(self, model_name: str, cache_dir: Path | None = None) -> None:
        # Imported here, so the other retrieval modules work without fastembed installed.
        from fastembed import TextEmbedding

        self.model_name = model_name
        self.query_prefix, self.passage_prefix = prefixes_for_model(model_name)
        self._model = TextEmbedding(
            model_name=model_name,
            cache_dir=str(cache_dir) if cache_dir else None,
        )

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [vector.tolist() for vector in self._model.embed(list(texts))]


def embed_chunks(
    chunks: list[ChunkRecord], embedder: Embedder, batch_size: int = 32
) -> list[list[float]]:
    """Embed every chunk's text, in batches, returning vectors in the same order."""
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    texts = [embedder.passage_prefix + chunk.text for chunk in chunks]
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        vectors.extend(embedder.embed(texts[start : start + batch_size]))
    return vectors


def embed_query(question: str, embedder: Embedder) -> list[float]:
    """Embed one question so it can be compared with chunk vectors."""
    return embedder.embed([embedder.query_prefix + question])[0]
