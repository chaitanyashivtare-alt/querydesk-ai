from querydesk.ingestion.lessons import (
    ContentsEntry,
    assign_lessons,
    find_contents_entries,
    find_heading_entries,
)

CONTENTS = (
    "Sr No. Title of Lesson\n\n"
    "Page No.\n"
    "1. Gravitation.........................1\n"
    "2. Periodic Classification of Element.......16\n"
    "3. Chemical reactions and equations.........30"
)
ENTRIES = [
    ContentsEntry("1", "Gravitation"),
    ContentsEntry("2", "Periodic Classification of Element"),
    ContentsEntry("3", "Chemical reactions and equations"),
]


def test_parses_lesson_list_from_contents_page():
    assert find_contents_entries([CONTENTS]) == ENTRIES


def test_text_without_dot_leaders_is_not_a_contents_page():
    assert find_contents_entries(["Just body text.", "1. What is matter?"]) == []


def test_contents_page_can_be_found_after_other_pages():
    assert find_contents_entries(["Preface text.", CONTENTS]) == ENTRIES


def test_valid_lesson_heading_is_matched():
    page = "1 1. What are the effects of a force? 1. Gravitation\n\nWe have seen in the previous standard"
    assert find_heading_entries(page, ENTRIES) == [ENTRIES[0]]


def test_heading_at_start_of_line_is_matched():
    assert find_heading_entries("1. Gravitation\n\nWe have seen", ENTRIES) == [ENTRIES[0]]


def test_title_match_ignores_case_and_punctuation():
    assert find_heading_entries("1. GRAVITATION.\n\nText", ENTRIES) == [ENTRIES[0]]


def test_numbered_exercise_questions_are_not_lessons():
    page = (
        "Exercises\n"
        "1. What are the effects of a force acting on an object?\n"
        "2. What types of forces are you familiar with?\n"
        "3. Name the three states of matter."
    )
    assert find_heading_entries(page, ENTRIES) == []


def test_numbered_line_with_unknown_title_is_not_a_lesson():
    assert find_heading_entries("3. Energy\nEnergy is the capacity to do work.", ENTRIES) == []


def test_number_must_match_the_title_in_contents():
    assert find_heading_entries("2. Gravitation\n\nText", ENTRIES) == []


def test_contents_page_itself_does_not_produce_headings():
    assert find_heading_entries(CONTENTS, ENTRIES) == []


def test_assign_lessons_carries_lesson_forward_and_reports_matches():
    raw_pages = [
        CONTENTS,
        "1. Gravitation\n\nFirst lesson text.",
        "Continuation text with no heading.",
        "2. Periodic Classification of Element\n\nSecond lesson text.",
    ]
    per_page, matched = assign_lessons(raw_pages, ENTRIES)

    assert per_page == [None, ENTRIES[0], ENTRIES[0], ENTRIES[1]]
    assert matched == {"1", "2"}


def test_page_starting_a_new_lesson_is_labelled_with_the_first_heading():
    raw_pages = ["1. Gravitation\nText.\n2. Periodic Classification of Element\nMore text."]
    per_page, matched = assign_lessons(raw_pages, ENTRIES)

    assert per_page == [ENTRIES[0]]
    assert matched == {"1", "2"}


def test_heading_with_no_space_after_number_is_matched():
    # Real PDF text: "2.Periodic Classification of Elements" (no space, plural).
    page = "2.Periodic Classification of Elements\nElements and their classification."
    assert find_heading_entries(page, ENTRIES) == [ENTRIES[1]]


def test_plural_or_small_spelling_difference_in_title_is_matched():
    assert find_heading_entries("2. Periodic Classification of Elements", ENTRIES) == [ENTRIES[1]]


def test_different_title_with_same_number_is_not_matched():
    assert find_heading_entries("2. Motion of Particles\nText.", ENTRIES) == []
