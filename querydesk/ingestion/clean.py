"""Conservative text cleaning for PDF-extracted text.

Only extraction artefacts are changed: odd line breaks, non-breaking spaces,
repeated spaces and split hyphenated words. No words, numbers or punctuation
are removed.
"""

from __future__ import annotations

import re
import unicodedata

# "photo-\nsynthesis" -> "photosynthesis". Joins only when both sides are
# lowercase English letters, so real compounds such as "well-\nKnown" are kept.
_LINE_BREAK_HYPHEN = re.compile(r"(?<=[a-z])-\n(?=[a-z])")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
_MULTI_SPACE = re.compile(r"[ \t]+")


def clean_text(raw: str) -> str:
    """Return cleaned text with paragraphs separated by one blank line."""
    text = unicodedata.normalize("NFC", raw)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\f", "\n")
    text = text.replace(" ", " ")
    text = _LINE_BREAK_HYPHEN.sub("", text)

    paragraphs = []
    for block in _PARAGRAPH_BREAK.split(text):
        # PDF line breaks usually fall mid-sentence, so lines inside one
        # paragraph are joined with a space.
        lines = [_MULTI_SPACE.sub(" ", line).strip() for line in block.split("\n")]
        joined = " ".join(line for line in lines if line)
        if joined:
            paragraphs.append(joined)
    return "\n\n".join(paragraphs)
