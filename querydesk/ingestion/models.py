"""Plain data records produced by the ingestion pipeline."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PageRecord:
    """Cleaned text of one PDF page, with its metadata."""

    source: str  # PDF file name, e.g. "science_part1.pdf"
    page_number: int  # 1-based physical page index inside the PDF
    chapter_number: str | None
    chapter_title: str | None
    text: str


@dataclass(frozen=True)
class ChunkRecord:
    """A piece of one page's text, ready for later retrieval steps."""

    chunk_id: str  # unique and deterministic, e.g. "science_part1-p003-c02"
    source: str
    chapter_number: str | None
    chapter_title: str | None
    page_number: int
    chunk_index: int  # 1-based position of this chunk within its page
    text: str
