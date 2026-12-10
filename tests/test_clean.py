from querydesk.ingestion.clean import clean_text


def test_joins_hyphenated_word_split_across_lines():
    assert clean_text("photo-\nsynthesis") == "photosynthesis"


def test_keeps_hyphen_before_capital_letter():
    cleaned = clean_text("well-\nKnown")
    assert "well-" in cleaned
    assert "Known" in cleaned


def test_joins_lines_inside_a_paragraph():
    assert clean_text("A plant needs\nsunlight and water.") == "A plant needs sunlight and water."


def test_keeps_paragraph_breaks_and_collapses_extra_blank_lines():
    assert clean_text("First paragraph.\n\n\n\nSecond paragraph.") == (
        "First paragraph.\n\nSecond paragraph."
    )


def test_replaces_non_breaking_spaces_and_repeated_spaces():
    assert clean_text("Heat  \t transfer") == "Heat transfer"


def test_normalises_unicode_to_nfc():
    assert clean_text("école") == "école"


def test_empty_or_blank_text_returns_empty_string():
    assert clean_text("") == ""
    assert clean_text("  \n \n  ") == ""


def test_does_not_remove_numbers_or_punctuation():
    text = "Q1. (a) 3.14 km/h = 0.8 m/s!"
    assert clean_text(text) == text
