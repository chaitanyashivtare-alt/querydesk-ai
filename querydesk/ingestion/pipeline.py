"""Ingestion pipeline: PDF -> pages -> chunks -> JSON files on disk.

Output layout for ``ingest_pdf(Path("science.pdf"), Path("data/processed"))``::

    data/processed/science/pages.json
    data/processed/science/chunks.json
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from .chapters import detect_chapter
from .chunk import split_text
from .clean import clean_text
from .extract import extract_raw_pages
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
class IngestionSummary:
    source: str
    pages_total: int
    pages_with_text: int
    chunks_total: int
    output_dir: Path


def build_pages(source: str, raw_pages: list[str], settings: IngestionSettings) -> list[PageRecord]:
    """Clean each page and attach chapter metadata.

    A chapter heading applies to the page it appears on and to the following
    pages until the next heading.
    """
    pages: list[PageRecord] = []
    chapter: tuple[str | None, str | None] = (None, None)
    for page_number, raw in enumerate(raw_pages, start=1):
        if settings.chapter_number is not None:
            chapter = (settings.chapter_number, settings.chapter_title)
        else:
            detected = detect_chapter(raw)
            if detected[0] is not None:
                chapter = detected
        pages.append(
            PageRecord(
                source=source,
                page_number=page_number,
                chapter_number=chapter[0],
                chapter_title=chapter[1],
                text=clean_text(raw),
            )
        )
    return pages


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

    pages = build_pages(source, extract_raw_pages(pdf_path), settings)
    chunks = build_chunks(pages, settings, document_id)

    document_dir = Path(output_dir) / document_id
    document_dir.mkdir(parents=True, exist_ok=True)
    _write_json(
        document_dir / "pages.json",
        {"source": source, "pages": [asdict(page) for page in pages]},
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
        output_dir=document_dir,
    )


def _safe_document_id(stem: str) -> str:
    """Turn a file name stem into an ID that is safe in file paths and chunk IDs."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_")
    return cleaned or "document"


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
