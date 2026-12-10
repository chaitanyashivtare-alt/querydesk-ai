"""End-to-end test of the ingestion pipeline on a small generated PDF.

The PDF is created in a temporary folder during the test. No real textbook
is used or committed. Requires PyMuPDF; the test is skipped if it is missing.
"""

import json
from pathlib import Path

import pytest

fitz = pytest.importorskip("pymupdf")

from querydesk.ingestion.pipeline import IngestionSettings, ingest_pdf  # noqa: E402

BODY = "Matter is anything that has mass and occupies space. "


def _make_sample_pdf(path: Path) -> None:
    document = fitz.open()
    rect = fitz.Rect(72, 72, 520, 760)

    contents = document.new_page()
    contents.insert_textbox(
        rect,
        "Sr No. Title of Lesson\nPage No.\n"
        "1. Matter.........................2\n"
        "2. Motion.........................3",
        fontsize=11,
    )

    matter = document.new_page()
    matter.insert_textbox(
        rect,
        "1. Matter\n" + BODY * 5 + "\nExercise\n"
        "1. What is matter?\n2. Name the three states of matter.",
        fontsize=11,
    )

    motion = document.new_page()
    motion.insert_textbox(
        rect,
        "2. Motion\nMotion is change in position over time. " * 3
        + "\n3. Energy\nEnergy is the capacity to do work.",
        fontsize=11,
    )

    document.new_page()  # blank page: should produce no chunks

    document.save(path)
    document.close()


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "sample_textbook.pdf"
    _make_sample_pdf(path)
    return path


def _load(output_dir: Path, name: str) -> dict:
    return json.loads((output_dir / "sample_textbook" / name).read_text(encoding="utf-8"))


def test_writes_pages_and_summary(sample_pdf, tmp_path):
    out = tmp_path / "out"
    summary = ingest_pdf(sample_pdf, out, IngestionSettings(chunk_size=200, chunk_overlap=30))

    assert summary.pages_total == 4
    assert summary.pages_with_text == 3
    assert summary.lessons_in_contents == 2
    assert summary.lessons_matched == 2
    assert summary.lessons_unmatched == []

    pages = _load(out, "pages.json")["pages"]
    assert [page["page_number"] for page in pages] == [1, 2, 3, 4]
    assert [page["chapter_number"] for page in pages] == [None, "1", "2", "2"]
    assert pages[1]["chapter_title"] == "Matter"
    assert pages[3]["text"] == ""


def test_exercise_questions_and_unlisted_headings_are_not_lessons(sample_pdf, tmp_path):
    out = tmp_path / "out"
    ingest_pdf(sample_pdf, out, IngestionSettings(chunk_size=200, chunk_overlap=30))

    pages = _load(out, "pages.json")["pages"]
    titles = {page["chapter_title"] for page in pages}
    assert titles == {None, "Matter", "Motion"}

    lessons = _load(out, "pages.json")
    assert [lesson["title"] for lesson in lessons["lessons_in_contents"]] == ["Matter", "Motion"]
    assert [lesson["title"] for lesson in lessons["lessons_matched_in_body"]] == ["Matter", "Motion"]


def test_chunks_keep_source_page_chapter_and_unique_ids(sample_pdf, tmp_path):
    out = tmp_path / "out"
    ingest_pdf(sample_pdf, out, IngestionSettings(chunk_size=200, chunk_overlap=30))

    chunks = _load(out, "chunks.json")["chunks"]
    assert chunks
    assert all(chunk["source"] == "sample_textbook.pdf" for chunk in chunks)
    assert {chunk["page_number"] for chunk in chunks} == {1, 2, 3}
    assert all(len(chunk["text"]) <= 200 for chunk in chunks)
    assert {chunk["chapter_number"] for chunk in chunks if chunk["page_number"] == 2} == {"1"}
    assert {chunk["chapter_number"] for chunk in chunks if chunk["page_number"] == 3} == {"2"}
    assert len({chunk["chunk_id"] for chunk in chunks}) == len(chunks)
    assert all(chunk["chunk_id"].startswith("sample_textbook-p") for chunk in chunks)


def test_chapter_override_applies_to_every_page(sample_pdf, tmp_path):
    out = tmp_path / "out"
    ingest_pdf(
        sample_pdf,
        out,
        IngestionSettings(chapter_number="9", chapter_title="Override"),
    )

    pages = _load(out, "pages.json")["pages"]
    assert {page["chapter_number"] for page in pages} == {"9"}
    assert {page["chapter_title"] for page in pages} == {"Override"}


def test_missing_pdf_raises_file_not_found(tmp_path):
    with pytest.raises(FileNotFoundError):
        ingest_pdf(tmp_path / "missing.pdf", tmp_path / "out")
