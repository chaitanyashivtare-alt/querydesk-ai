from querydesk.ingestion.chapters import detect_chapter


def test_detects_chapter_number_and_title():
    assert detect_chapter("Chapter 3: Heat\nHeat is a form of energy.") == ("3", "Heat")


def test_detection_is_case_insensitive():
    assert detect_chapter("CHAPTER 12 Light and sound") == ("12", "Light and sound")


def test_heading_without_title_returns_number_only():
    assert detect_chapter("Chapter 4\nSome body text.") == ("4", None)


def test_page_without_heading_returns_none():
    assert detect_chapter("Matter is anything that has mass.") == (None, None)


def test_word_chapter_in_body_text_is_not_a_heading():
    assert detect_chapter("The chapter 2 exercises are useful.") == (None, None)


def test_heading_far_down_the_page_is_ignored():
    filler = "\n".join(f"Line {i}" for i in range(10))
    assert detect_chapter(filler + "\nChapter 5 Late heading") == (None, None)
