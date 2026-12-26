import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.bm25 import BM25Index, tokenize


def make_chunk(number: int, text: str, page: int = 1, lesson: str | None = "1") -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"doc-p{page:03d}-c{number:02d}",
        source="doc.pdf",
        chapter_number=lesson,
        chapter_title="Title" if lesson else None,
        page_number=page,
        chunk_index=1,
        text=text,
    )


CHUNKS = [
    make_chunk(1, "Photosynthesis converts light energy into chemical energy.", page=10, lesson="2"),
    make_chunk(2, "The kinetic energy of a moving body depends on its mass.", page=11, lesson="3"),
    make_chunk(3, "The cell is the basic unit of life.", page=12),
]


def test_tokenize_lowercases_and_drops_punctuation():
    assert tokenize("Kinetic-energy, F = ma!") == ["kinetic", "energy", "f", "ma"]


def test_chunk_with_all_query_words_ranks_first():
    hits = BM25Index(CHUNKS).search("kinetic energy")
    assert hits[0].chunk.chunk_id == CHUNKS[1].chunk_id


def test_rare_word_finds_its_chunk_and_keeps_metadata():
    hits = BM25Index(CHUNKS).search("photosynthesis")
    assert len(hits) == 1
    assert hits[0].chunk.page_number == 10
    assert hits[0].chunk.chapter_number == "2"
    assert hits[0].score > 0


def test_more_occurrences_of_a_word_score_higher():
    chunks = [
        make_chunk(1, "energy once here"),
        make_chunk(2, "energy energy energy"),
    ]
    hits = BM25Index(chunks).search("energy")
    assert [hit.chunk.chunk_id for hit in hits] == [chunks[1].chunk_id, chunks[0].chunk_id]


def test_unknown_words_return_no_hits():
    assert BM25Index(CHUNKS).search("quantum") == []


def test_empty_query_returns_no_hits():
    assert BM25Index(CHUNKS).search("   ") == []


def test_top_k_limits_the_number_of_hits():
    hits = BM25Index(CHUNKS).search("the", top_k=1)
    assert len(hits) == 1


def test_identical_scores_keep_original_order():
    chunks = [make_chunk(1, "water boils"), make_chunk(2, "water boils")]
    hits = BM25Index(chunks).search("water")
    assert [hit.chunk.chunk_id for hit in hits] == [chunks[0].chunk_id, chunks[1].chunk_id]


def test_empty_collection_returns_no_hits():
    assert BM25Index([]).search("energy") == []


def test_invalid_parameters_raise_value_error():
    with pytest.raises(ValueError):
        BM25Index(CHUNKS, b=1.5)
    with pytest.raises(ValueError):
        BM25Index(CHUNKS).search("energy", top_k=0)


def test_marathi_words_stay_whole():
    from querydesk.retrieval.bm25 import tokenize

    assert tokenize("आधुनिक इतिहासलेखनाची चार प्रमुख वैशिष्ट्ये") == [
        "आधुनिक",
        "इतिहासलेखनाची",
        "चार",
        "प्रमुख",
        "वैशिष्ट्ये",
    ]


def test_marathi_danda_is_dropped_and_english_unchanged():
    from querydesk.retrieval.bm25 import tokenize

    assert tokenize("पहिला भाग।") == ["पहिला", "भाग"]
    assert tokenize("Newlands' law, 1866!") == ["newlands", "law", "1866"]
