"""Ingestion pipeline: PDF -> pages -> chunks -> JSON files on disk.

Output layout for ``ingest_pdf(Path("science.pdf"), Path("data/processed"))``::

    data/processed/science/pages.json
    data/processed/science/chunks.json

Lesson detection, in order of preference:

1. ``chapter_number`` set in the settings: that label is used for every page.
2. A contents page lists the lessons: body headings are matched against it.
3. Otherwise a ``Chapter N`` heading at the top of a page is used.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .chapters import detect_chapter
from .chunk import split_text
from .clean import clean_text
from .extract import extract_raw_pages
from .lessons import ContentsEntry, assign_lessons, find_contents_entries
from .models import ChunkRecord, PageRecord


@dataclass(frozen=True)
class IngestionSettings:
    chunk_size: int = 1000  # characters per chunk
    chunk_overlap: int = 150  # characters shared by neighbouring chunks
    # If set, every page gets this chapter instead of detecting headings.
    chapter_number: str | None = None
    chapter_title: str | None = None

    def __post_init__(self) -> None:
        if self.chunk_size <= 0:
            raise ValueError("chunk_size must be positive")
        if not 0 <= self.chunk_overlap < self.chunk_size:
            raise ValueError("chunk_overlap must be >= 0 and smaller than chunk_size")


@dataclass(frozen=True)
class BuildResult:
    pages: list[PageRecord]
    lessons_in_contents: list[ContentsEntry] = field(default_factory=list)
    lessons_matched: list[ContentsEntry] = field(default_factory=list)


@dataclass(frozen=True)
class IngestionSummary:
    source: str
    pages_total: int
    pages_with_text: int
    chunks_total: int
    lessons_in_contents: int
    lessons_matched: int
    lessons_unmatched: list[str]  # "N Title" for each contents lesson not found in the body
    output_dir: Path


def build_pages(source: str, raw_pages: list[str], settings: IngestionSettings) -> BuildResult:
    """Clean each page and attach lesson (chapter) metadata."""
    if settings.chapter_number is not None:
        labels = [(settings.chapter_number, settings.chapter_title)] * len(raw_pages)
        contents: list[ContentsEntry] = []
        matched: list[ContentsEntry] = []
    else:
        contents = find_contents_entries(raw_pages)
        if contents:
            per_page, matched_numbers = assign_lessons(raw_pages, contents)
            labels = [(entry.number, entry.title) if entry else (None, None) for entry in per_page]
            matched = [entry for entry in contents if entry.number in matched_numbers]
        else:
            labels = _chapter_pattern_labels(raw_pages)
            matched = []

    pages = [
        PageRecord(
            source=source,
            page_number=page_number,
            chapter_number=label[0],
            chapter_title=label[1],
            text=clean_text(raw),
        )
        for page_number, (raw, label) in enumerate(zip(raw_pages, labels), start=1)
    ]
    return BuildResult(pages=pages, lessons_in_contents=contents, lessons_matched=matched)


def build_chunks(
    pages: list[PageRecord], settings: IngestionSettings, document_id: str
) -> list[ChunkRecord]:
    """Split each page separately, so every chunk maps to exactly one page."""
    chunks: list[ChunkRecord] = []
    for page in pages:
        pieces = split_text(page.text, settings.chunk_size, settings.chunk_overlap)
        for chunk_index, piece in enumerate(pieces, start=1):
            chunks.append(
                ChunkRecord(
                    chunk_id=f"{document_id}-p{page.page_number:03d}-c{chunk_index:02d}",
                    source=page.source,
                    chapter_number=page.chapter_number,
                    chapter_title=page.chapter_title,
                    page_number=page.page_number,
                    chunk_index=chunk_index,
                    text=piece,
                )
            )
    return chunks


def ingest_pdf(
    pdf_path: Path, output_dir: Path, settings: IngestionSettings | None = None
) -> IngestionSummary:
    """Run the full pipeline for one PDF and write ``pages.json`` and ``chunks.json``."""
    settings = settings or IngestionSettings()
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    source = pdf_path.name
    document_id = _safe_document_id(pdf_path.stem)

    built = build_pages(source, extract_raw_pages(pdf_path), settings)
    pages = built.pages
    chunks = build_chunks(pages, settings, document_id)

    matched_numbers = {entry.number for entry in built.lessons_matched}
    unmatched = [
        f"{entry.number} {entry.title}"
        for entry in built.lessons_in_contents
        if entry.number not in matched_numbers
    ]

    document_dir = Path(output_dir) / document_id
    document_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        document_dir / "pages.json",
        {
            "source": source,
            "lessons_in_contents": [asdict(entry) for entry in built.lessons_in_contents],
            "lessons_matched_in_body": [asdict(entry) for entry in built.lessons_matched],
            "pages": [asdict(page) for page in pages],
        },
    )
    _write_json(
        document_dir / "chunks.json",
        {
            "source": source,
            "settings": asdict(settings),
            "chunks": [asdict(chunk) for chunk in chunks],
        },
    )

    return IngestionSummary(
        source=source,
        pages_total=len(pages),
        pages_with_text=sum(1 for page in pages if page.text),
        chunks_total=len(chunks),
        lessons_in_contents=len(built.lessons_in_contents),
        lessons_matched=len(built.lessons_matched),
        lessons_unmatched=unmatched,
        output_dir=document_dir,
    )


def _chapter_pattern_labels(raw_pages: list[str]) -> list[tuple[str | None, str | None]]:
    """Fallback: use ``Chapter N`` headings, carried forward until the next heading."""
    labels: list[tuple[str | None, str | None]] = []
    current: tuple[str | None, str | None] = (None, None)
    for raw in raw_pages:
        detected = detect_chapter(raw)
        if detected[0] is not None:
            current = detected
        labels.append(current)
    return labels


def _safe_document_id(stem: str) -> str:
    """Turn a file name stem into an ID that is safe in file paths and chunk IDs."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    return cleaned or "document"


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
