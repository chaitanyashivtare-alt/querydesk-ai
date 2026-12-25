import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.search import retrieve


def make_chunk(number: int, text: str) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"doc-p001-c{number:02d}",
        source="doc.pdf",
        chapter_number="1",
        chapter_title="Title",
        page_number=1,
        chunk_index=number,
        text=text,
    )


CHUNKS = [
    make_chunk(1, "kinetic energy of a moving body"),
    make_chunk(2, "the cell is the unit of life"),
    make_chunk(3, "motion of objects through space"),
]
VECTORS = {
    CHUNKS[0].chunk_id: [0.0, 1.0],
    CHUNKS[1].chunk_id: [0.0, -1.0],
    CHUNKS[2].chunk_id: [1.0, 0.0],
}


class FakeEmbedder:
    """Every question maps to the vector [1, 0], which points at chunk 3."""

    query_prefix = ""
    passage_prefix = ""

    def embed(self, texts):
        return [[1.0, 0.0] for _ in texts]


def test_bm25_mode_needs_only_the_chunks():
    hits = retrieve("kinetic energy", CHUNKS, mode="bm25")
    assert hits[0].chunk.chunk_id == CHUNKS[0].chunk_id


def test_semantic_mode_ranks_by_vector_similarity():
    hits = retrieve("anything", CHUNKS, mode="semantic", top_k=1, vectors_by_id=VECTORS, embedder=FakeEmbedder())
    assert hits[0].chunk.chunk_id == CHUNKS[2].chunk_id


def test_hybrid_mode_returns_keyword_and_meaning_matches():
    hits = retrieve(
        "kinetic energy", CHUNKS, mode="hybrid", top_k=3, vectors_by_id=VECTORS, embedder=FakeEmbedder()
    )
    ids = [hit.chunk.chunk_id for hit in hits]
    assert CHUNKS[0].chunk_id in ids
    assert CHUNKS[2].chunk_id in ids


def test_semantic_mode_without_vectors_raises_value_error():
    with pytest.raises(ValueError):
        retrieve("anything", CHUNKS, mode="semantic")


def test_missing_vectors_for_some_chunks_raises_value_error():
    partial = {CHUNKS[0].chunk_id: [1.0, 0.0]}
    with pytest.raises(ValueError):
        retrieve("anything", CHUNKS, mode="hybrid", vectors_by_id=partial, embedder=FakeEmbedder())


def test_unknown_mode_raises_value_error():
    with pytest.raises(ValueError):
        retrieve("anything", CHUNKS, mode="magic")


def test_zero_top_k_raises_value_error():
    with pytest.raises(ValueError):
        retrieve("anything", CHUNKS, mode="bm25", top_k=0)
