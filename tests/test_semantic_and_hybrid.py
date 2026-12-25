import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.bm25 import BM25Index
from querydesk.retrieval.hybrid import hybrid_search, reciprocal_rank_fusion
from querydesk.retrieval.semantic import SemanticIndex, cosine_similarity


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


def test_cosine_identical_vectors_score_one():
    assert cosine_similarity([1.0, 2.0], [1.0, 2.0]) == pytest.approx(1.0)


def test_cosine_perpendicular_vectors_score_zero():
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == pytest.approx(0.0)


def test_cosine_zero_vector_scores_zero_instead_of_crashing():
    assert cosine_similarity([0.0, 0.0], [1.0, 2.0]) == 0.0


def test_cosine_rejects_vectors_of_different_lengths():
    with pytest.raises(ValueError):
        cosine_similarity([1.0], [1.0, 2.0])


def test_semantic_search_puts_closest_vector_first():
    chunks = [make_chunk(1, "a"), make_chunk(2, "b"), make_chunk(3, "c")]
    index = SemanticIndex(chunks, [[1.0, 0.0], [0.9, 0.1], [0.0, 1.0]])

    hits = index.search([1.0, 0.0], top_k=2)

    assert [hit.chunk.chunk_id for hit in hits] == [chunks[0].chunk_id, chunks[1].chunk_id]


def test_semantic_index_requires_one_vector_per_chunk():
    with pytest.raises(ValueError):
        SemanticIndex([make_chunk(1, "a")], [[1.0], [2.0]])


def test_rrf_item_ranked_high_in_both_lists_comes_first():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["b", "a", "d"]], top_k=4)
    # a and b tie (first and second place in both lists), so the alphabetical order decides.
    assert [item_id for item_id, _ in fused][:2] == ["a", "b"]


def test_rrf_keeps_items_that_appear_in_only_one_list():
    fused = reciprocal_rank_fusion([["x"], ["y"]], top_k=5)
    assert {item_id for item_id, _ in fused} == {"x", "y"}


def test_hybrid_finds_a_keyword_only_match_and_a_meaning_only_match():
    chunks = [
        make_chunk(1, "kinetic energy of a moving body"),  # matches the words
        make_chunk(2, "the cell is the unit of life"),
        make_chunk(3, "motion of objects through space"),  # matches the meaning only
    ]
    bm25 = BM25Index(chunks)
    # The query vector points the same way as chunk 3's vector.
    semantic = SemanticIndex(chunks, [[0.0, 1.0], [0.0, -1.0], [1.0, 0.0]])

    hits = hybrid_search("kinetic energy", bm25, semantic, query_vector=[1.0, 0.0], top_k=3)
    ids = [hit.chunk.chunk_id for hit in hits]

    assert chunks[0].chunk_id in ids
    assert chunks[2].chunk_id in ids
    assert ids[0] == chunks[0].chunk_id  # found by both searches' top ranks
