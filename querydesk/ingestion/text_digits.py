"""Convert Devanagari (Marathi and Hindi) digits to the ASCII digits 0-9.

Textbooks in Marathi number their lessons with ० १ २ ... ९. The lesson
finder works with ASCII digits, so it converts the page text first. The
text that is stored in the chunks is not changed.
"""

from __future__ import annotations

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def to_ascii_digits(text: str) -> str:
    return text.translate(_DEVANAGARI_DIGITS)
