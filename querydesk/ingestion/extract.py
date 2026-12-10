"""Read raw text page by page from a PDF with PyMuPDF."""

from __future__ import annotations

from pathlib import Path

import pymupdf  # PyMuPDF


def extract_raw_pages(pdf_path: Path) -> list[str]:
    """Return the raw text of every page in order (index 0 is page 1)."""
    with pymupdf.open(pdf_path) as document:
        return [page.get_text("text") for page in document]
