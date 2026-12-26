from querydesk.ingestion.chapters import detect_chapter
from querydesk.ingestion.lessons import (
    assign_lessons,
    find_contents_entries,
    find_heading_entries,
)
from querydesk.ingestion.text_digits import to_ascii_digits

CONTENTS = (
    "अनुक्रमणिका\n"
    "१. इतिहासलेखन .......... ३\n"
    "२. भारतातील प्राचीन समाज .......... ११\n"
)
BODY = "२. भारतातील प्राचीन समाज\nमजकूर\n"


def test_devanagari_digits_become_ascii():
    assert to_ascii_digits("१.२ आधुनिक ०९") == "1.2 आधुनिक 09"


def test_plain_text_is_unchanged():
    assert to_ascii_digits("History 2026") == "History 2026"


def test_contents_entries_use_ascii_numbers():
    entries = find_contents_entries([CONTENTS])
    assert [entry.number for entry in entries] == ["1", "2"]
    assert entries[1].title == "भारतातील प्राचीन समाज"


def test_marathi_body_heading_matches_entry():
    entries = find_contents_entries([CONTENTS])
    headings = find_heading_entries(BODY, entries)
    assert [entry.number for entry in headings] == ["2"]


def test_assign_lessons_with_marathi_numbers():
    entries = find_contents_entries([CONTENTS])
    per_page, matched = assign_lessons([BODY], entries)
    assert per_page[0].number == "2"
    assert matched == {"2"}


def test_chapter_heading_with_marathi_digits():
    assert detect_chapter("Chapter ३ Heat\nbody") == ("3", "Heat")
