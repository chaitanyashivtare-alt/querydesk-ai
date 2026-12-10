import pytest

from querydesk.ingestion.chunk import split_text


def _long_text(word_count: int = 200) -> str:
    return " ".join(f"word{i:03d}" for i in range(word_count))


def test_short_text_is_one_chunk():
    assert split_text("Short text.", chunk_size=100, chunk_overlap=10) == ["Short text."]


def test_blank_text_gives_no_chunks():
    assert split_text("   \n  ", chunk_size=100, chunk_overlap=10) == []


def test_long_text_respects_chunk_size_and_keeps_every_word():
    text = _long_text()
    chunks = split_text(text, chunk_size=120, chunk_overlap=20)

    assert len(chunks) > 1
    assert all(len(chunk) <= 120 for chunk in chunks)
    words_in_chunks = set(" ".join(chunks).split())
    assert set(text.split()) <= words_in_chunks


def test_neighbouring_chunks_overlap():
    chunks = split_text(_long_text(), chunk_size=120, chunk_overlap=20)

    for first, second in zip(chunks, chunks[1:]):
        assert first.split()[-1] in second.split()


def test_zero_overlap_still_makes_progress():
    chunks = split_text(_long_text(), chunk_size=50, chunk_overlap=0)
    assert len(chunks) > 1
    assert all(chunks)


@pytest.mark.parametrize(
    ("size", "overlap"),
    [(0, 0), (-5, 0), (100, 100), (100, -1)],
)
def test_invalid_settings_raise_value_error(size, overlap):
    with pytest.raises(ValueError):
        split_text("some text", chunk_size=size, chunk_overlap=overlap)
