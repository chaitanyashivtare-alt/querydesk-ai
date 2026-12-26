"""Detect chapter headings such as "Chapter 3 Heat" at the top of a page."""

from __future__ import annotations

import re

from .text_digits import to_ascii_digits

# Matches "Chapter 3", "CHAPTER 12: Light", "Chapter 4 – Heat" and similar.
_CHAPTER_HEADING = re.compile(
    r"^chapter\s+(\d+)\b[\s:.\-–—]*(.*)$",
    re.IGNORECASE,
)
# Headings are only looked for near the top of a page to avoid matching
# sentences in the body text that happen to start with "Chapter".
HEADING_SCAN_LINES = 5


def detect_chapter(page_text: str) -> tuple[str | None, str | None]:
    """Return ``(chapter_number, chapter_title)`` if a heading is found, else ``(None, None)``."""
    lines = [line.strip() for line in to_ascii_digits(page_text).splitlines() if line.strip()]
    for line in lines[:HEADING_SCAN_LINES]:
        match = _CHAPTER_HEADING.match(line)
        if match:
            title = match.group(2).strip() or None
            return match.group(1), title
    return None, None
