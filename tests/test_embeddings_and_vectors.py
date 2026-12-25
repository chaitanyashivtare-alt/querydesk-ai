from pathlib import Path

import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.embeddings import embed_chunks, embed_query, prefixes_for_model
from querydesk.retrieval.vector_store import load_vectors, save_vectors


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


class FakeEmbedder:
    """Stands in for the real model: the vector is just the text length. No download needed."""

    query_prefix = ""
    passage_prefix = ""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts):
        self.calls.append(list(texts))
        return [[float(len(text))] for text in texts]


def test_e5_models_get_query_and_passage_prefixes():
    assert prefixes_for_model("intfloat/multilingual-e5-large") == ("query: ", "passage: ")


def test_other_models_get_no_prefixes():
    assert prefixes_for_model("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2") == ("", "")


def test_prefixes_are_applied_to_chunks_and_questions():
    class PrefixedFake(FakeEmbedder):
        query_prefix = "query: "
        passage_prefix = "passage: "

    fake = PrefixedFake()
    embed_chunks([make_chunk(1, "abc")], fake)
    embed_query("hi", fake)

    assert fake.calls[0] == ["passage: abc"]
    assert fake.calls[1] == ["query: hi"]


def test_embed_chunks_batches_and_keeps_order():
    chunks = [make_chunk(i, "x" * i) for i in range(1, 6)]  # lengths 1..5
    fake = FakeEmbedder()

    vectors = embed_chunks(chunks, fake, batch_size=2)

    assert vectors == [[1.0], [2.0], [3.0], [4.0], [5.0]]
    assert [len(batch) for batch in fake.calls] == [2, 2, 1]


def test_embed_chunks_rejects_zero_batch_size():
    with pytest.raises(ValueError):
        embed_chunks([make_chunk(1, "a")], FakeEmbedder(), batch_size=0)


def test_embed_query_returns_one_vector():
    assert embed_query("hello", FakeEmbedder()) == [5.0]


def test_vectors_round_trip_through_json(tmp_path: Path):
    path = tmp_path / "vectors.json"
    save_vectors(path, "model-x", ["a", "b"], [[1.0, 2.0], [3.0, 4.0]])

    model_name, vectors = load_vectors(path)

    assert model_name == "model-x"
    assert vectors == {"a": [1.0, 2.0], "b": [3.0, 4.0]}


def test_save_vectors_rejects_mismatched_counts(tmp_path: Path):
    with pytest.raises(ValueError):
        save_vectors(tmp_path / "vectors.json", "model-x", ["a"], [[1.0], [2.0]])
