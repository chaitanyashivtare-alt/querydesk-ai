"""One entry point for all three search modes: bm25, semantic and hybrid.

The command-line tool and the future web API should both call ``retrieve``,
so the search rules live in one place.
"""

from __future__ import annotations

from typing import Mapping

from querydesk.ingestion.models import ChunkRecord

from .bm25 import BM25Index, SearchHit
from .embeddings import Embedder, embed_query
from .hybrid import hybrid_search
from .semantic import SemanticIndex

MODES = ("bm25", "semantic", "hybrid")


def retrieve(
    query: str,
    chunks: list[ChunkRecord],
    mode: str,
    top_k: int = 5,
    vectors_by_id: Mapping[str, list[float]] | None = None,
    embedder: Embedder | None = None,
) -> list[SearchHit]:
    """Return the best chunks for ``query`` using the chosen mode.

    ``bm25`` needs only the chunks. ``semantic`` and ``hybrid`` also need the
    vectors (keyed by chunk ID) and an embedder for the same model that made them.
    """
    if mode not in MODES:
        raise ValueError(f"mode must be one of: {', '.join(MODES)}")
    if top_k <= 0:
        raise ValueError("top_k must be positive")

    bm25 = BM25Index(chunks)
    if mode == "bm25":
        return bm25.search(query, top_k=top_k)

    if vectors_by_id is None or embedder is None:
        raise ValueError(f"{mode} search needs vectors and an embedder")
    missing = [chunk.chunk_id for chunk in chunks if chunk.chunk_id not in vectors_by_id]
    if missing:
        raise ValueError(
            f"vectors are missing for {len(missing)} chunks; rebuild them with build_embeddings"
        )

    semantic = SemanticIndex(chunks, [vectors_by_id[chunk.chunk_id] for chunk in chunks])
    query_vector = embed_query(query, embedder)
    if mode == "semantic":
        return semantic.search(query_vector, top_k=top_k)
    return hybrid_search(query, bm25, semantic, query_vector, top_k=top_k)
