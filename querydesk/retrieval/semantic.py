"""Semantic search: rank chunks by how closely their vectors match the question's vector."""

from __future__ import annotations

import math
from typing import Iterable

from querydesk.ingestion.models import ChunkRecord

from .bm25 import SearchHit


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Return how much two vectors point the same way: 1 = same direction, 0 = unrelated."""
    if len(a) != len(b):
        raise ValueError("vectors must have the same length")
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class SemanticIndex:
    """Holds one vector per chunk and compares a question vector against all of them."""

    def __init__(self, chunks: Iterable[ChunkRecord], vectors: Iterable[list[float]]) -> None:
        self._chunks = list(chunks)
        self._vectors = [list(vector) for vector in vectors]
        if len(self._chunks) != len(self._vectors):
            raise ValueError("there must be exactly one vector per chunk")

    def search(self, query_vector: list[float], top_k: int = 5) -> list[SearchHit]:
        if top_k <= 0:
            raise ValueError("top_k must be positive")
        scored = [
            (cosine_similarity(query_vector, vector), index)
            for index, vector in enumerate(self._vectors)
        ]
        ranked = sorted(scored, key=lambda item: (-item[0], item[1]))[:top_k]
        return [SearchHit(chunk=self._chunks[index], score=score) for score, index in ranked]
