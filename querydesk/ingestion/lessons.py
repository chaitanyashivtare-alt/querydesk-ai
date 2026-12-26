"""Find lessons from a textbook's contents page and match them to body headings.

The contents page lists entries such as ``1. Gravitation.........1``. A body
heading counts as a lesson only when its number and its title both match an
entry from that list. Numbered exercise questions such as ``1. What is
matter?`` therefore never become lessons, and neither do body headings that
are missing from the contents page.

This module only uses the raw page text, so it can be tested without PyMuPDF.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass

from .text_digits import to_ascii_digits

# A contents entry: number, title, dot leaders, then the page number.
_CONTENTS_ENTRY = re.compile(r"(\d{1,2})\.\s+(.+?)\s*\.{3,}\s*\d+", re.DOTALL)
# A numbered item in the body. The space after the dot is optional, because
# PDF text often reads "2.Periodic". Group 2 is the rest of the line. The
# lookahead lets matches overlap, so a heading that follows other numbered
# text on the same line is still found.
_NUMBERED_LINE = re.compile(r"(?=(?<![\w.])(\d{1,2})\.[ \t]*([^\n]*))")

# Three or more dots in a row are dot leaders, which only appear on contents lines.
_DOT_LEADERS = re.compile(r"\.{3,}")

# A page counts as the contents page only if it lists at least this many lessons.
MIN_CONTENTS_ENTRIES = 2
# How closely the start of a body heading must match a contents title (0 to 1).
# 0.9 accepts small differences such as "Element" vs "Elements" but rejects
# different titles.
TITLE_SIMILARITY = 0.9


@dataclass(frozen=True)
class ContentsEntry:
    number: str
    title: str


def find_contents_entries(raw_pages: list[str]) -> list[ContentsEntry]:
    """Return the lesson list from the first page that looks like a contents page."""
    for page_text in raw_pages:
        entries = _parse_contents_page(page_text)
        if len(entries) >= MIN_CONTENTS_ENTRIES:
            return entries
    return []


def find_heading_entries(page_text: str, entries: list[ContentsEntry]) -> list[ContentsEntry]:
    """Return the contents entries whose heading appears on this page, in page order."""
    page_text = to_ascii_digits(page_text)
    by_number = {entry.number: entry for entry in entries}
    found: list[ContentsEntry] = []
    for match in _NUMBERED_LINE.finditer(page_text):
        # Contents lines have dot leaders ("Gravitation....1"). They are not body
        # headings, so skip them, otherwise the contents page would match itself.
        if _DOT_LEADERS.search(match.group(2)):
            continue
        entry = by_number.get(match.group(1))
        if entry and _title_matches(match.group(2), entry.title):
            found.append(entry)
    return found


def assign_lessons(
    raw_pages: list[str], entries: list[ContentsEntry]
) -> tuple[list[ContentsEntry | None], set[str]]:
    """Give each page a lesson, and return the set of lesson numbers found in the body.

    A page takes the first lesson heading on it, which is where that page's
    text usually starts. Pages with no heading keep the most recent lesson.
    A page that starts a new lesson partway through is therefore labelled
    with the lesson it starts with.
    """
    per_page: list[ContentsEntry | None] = []
    matched_numbers: set[str] = set()
    current: ContentsEntry | None = None
    for page_text in raw_pages:
        headings = find_heading_entries(page_text, entries)
        if headings:
            matched_numbers.update(entry.number for entry in headings)
            per_page.append(headings[0])
            current = headings[-1]
        else:
            per_page.append(current)
    return per_page, matched_numbers


def _parse_contents_page(page_text: str) -> list[ContentsEntry]:
    page_text = to_ascii_digits(page_text)
    entries = []
    for match in _CONTENTS_ENTRY.finditer(page_text):
        title = " ".join(match.group(2).split())
        entries.append(ContentsEntry(number=match.group(1), title=title))
    return entries


def _title_matches(body_text: str, title: str) -> bool:
    """Compare the start of the body text with a contents title.

    Only as many words as the title has are compared, so a heading followed
    by more text on the same line still matches.
    """
    title_words = _normalise(title).split()
    body_words = _normalise(body_text).split()[: len(title_words)]
    if not title_words or not body_words:
        return False
    similarity = difflib.SequenceMatcher(
        None, " ".join(title_words), " ".join(body_words)
    ).ratio()
    return similarity >= TITLE_SIMILARITY


def _normalise(text: str) -> str:
    """Lowercase and drop punctuation so that titles compare reliably."""
    return " ".join(re.findall(r"\w+", text.lower()))
