"""Hybrid search: combine keyword (BM25) and semantic rankings.

Keyword search finds exact words, which matters for names and terms such as
"Mendeleev". Semantic search finds meaning, even when the words differ.
Combining both works better than either alone.

The two rankings have different score scales (BM25 scores and cosine
similarities cannot be compared directly), so we combine the RANKS instead,
using reciprocal rank fusion (RRF).
"""

from __future__ import annotations

from collections import defaultdict

from .bm25 import BM25Index, SearchHit
from .semantic import SemanticIndex

# Standard RRF constant. It stops the top-ranked item from dominating.
RRF_K = 60


def reciprocal_rank_fusion(
    rankings: list[list[str]], top_k: int, k: int = RRF_K
) -> list[tuple[str, float]]:
    """Combine several ranked lists of IDs. Each list adds 1 / (k + rank) to an ID's score.

    An ID that ranks well in several lists gets a higher total. Ties are
    broken alphabetically so the result is always the same.
    """
    if top_k <= 0:
        raise ValueError("top_k must be positive")
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] += 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:top_k]


def hybrid_search(
    query: str,
    bm25: BM25Index,
    semantic: SemanticIndex,
    query_vector: list[float],
    top_k: int = 5,
    candidate_k: int = 20,
) -> list[SearchHit]:
    """Run both searches, then fuse their rankings.

    ``candidate_k`` is how many results each search contributes before fusion.
    """
    keyword_hits = bm25.search(query, top_k=candidate_k)
    meaning_hits = semantic.search(query_vector, top_k=candidate_k)

    fused = reciprocal_rank_fusion(
        [
            [hit.chunk.chunk_id for hit in keyword_hits],
            [hit.chunk.chunk_id for hit in meaning_hits],
        ],
        top_k=top_k,
    )
    chunk_by_id = {hit.chunk.chunk_id: hit.chunk for hit in keyword_hits + meaning_hits}
    return [SearchHit(chunk=chunk_by_id[chunk_id], score=score) for chunk_id, score in fused]
