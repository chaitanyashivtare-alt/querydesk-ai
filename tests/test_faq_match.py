import json

import pytest

from querydesk.faq.match import Faq, FaqIndex, load_faqs


def lower_words(text: str) -> list[str]:
    # Simple stand-in for the NLTK preprocessor, so these tests need no NLTK data.
    return text.lower().replace("?", "").split()


FAQS = [
    Faq("faq-001", "What is the force on a current-carrying conductor?", "It is the magnetic force.", 70),
    Faq("faq-002", "What does the split ring do in a motor?", "It reverses the current.", 71),
    Faq("faq-003", "How is the magnetic field around a wire shown?", "With concentric circles.", 66),
]


def test_closest_question_returns_its_answer():
    match = FaqIndex(FAQS, preprocess=lower_words).best("What does the split ring do?")
    assert match is not None
    assert match.faq.faq_id == "faq-002"
    assert match.faq.answer == "It reverses the current."
    assert match.faq.page_number == 71


def test_unrelated_question_returns_none():
    assert FaqIndex(FAQS, preprocess=lower_words).best("Who won the cricket match?") is None


def test_question_with_only_unknown_words_returns_none():
    assert FaqIndex(FAQS, preprocess=lower_words).best("zzz qqq") is None


def test_score_is_between_zero_and_one():
    match = FaqIndex(FAQS, preprocess=lower_words).best("force on a conductor")
    assert match is not None
    assert 0 < match.score <= 1


def test_threshold_controls_how_strict_matching_is():
    strict = FaqIndex(FAQS, preprocess=lower_words, threshold=0.99)
    assert strict.best("What does the split ring do in a motor?") is not None
    assert strict.best("split ring") is None


def test_empty_faq_list_is_rejected():
    with pytest.raises(ValueError):
        FaqIndex([], preprocess=lower_words)


def test_load_faqs_reads_json(tmp_path):
    path = tmp_path / "faqs.json"
    path.write_text(
        json.dumps([{"question": "Q one?", "answer": "A one.", "page": 5}, {"question": "Q two?", "answer": "A two."}]),
        encoding="utf-8",
    )
    faqs = load_faqs(path)
    assert [faq.faq_id for faq in faqs] == ["faq-001", "faq-002"]
    assert faqs[0].page_number == 5
    assert faqs[1].page_number is None


@pytest.mark.parametrize(
    "content",
    ['[]', '{"question": "x"}', '[{"question": "Q", "answer": ""}]', '["text"]'],
)
def test_load_faqs_rejects_bad_files(tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_faqs(path)


def test_nltk_preprocessor_removes_stopwords_and_stems():
    pytest.importorskip("nltk")
    from querydesk.faq.match import NltkPreprocessor

    try:
        words = NltkPreprocessor()("What is the force on the conductors?")
    except RuntimeError:
        pytest.skip("NLTK stopwords data is not downloaded")
    assert "the" not in words and "is" not in words
    assert "force" in words
    assert "conductor" in words  # plural lemmatised to singular


def test_lesson_number_and_title_are_read(tmp_path):
    path = tmp_path / "faqs.json"
    path.write_text(
        json.dumps([{"question": "Q one?", "answer": "A one.", "page": 5,
                     "lesson": "Lesson 4: Effects of electric current"}]),
        encoding="utf-8",
    )
    faq = load_faqs(path)[0]
    assert faq.lesson_number == "4"
    assert faq.lesson_title == "Effects of electric current"


def test_missing_lesson_is_allowed(tmp_path):
    path = tmp_path / "faqs.json"
    path.write_text(json.dumps([{"question": "Q one?", "answer": "A one."}]), encoding="utf-8")
    faq = load_faqs(path)[0]
    assert faq.lesson_number is None and faq.lesson_title is None


def test_synonyms_map_question_words_to_faq_words():
    from querydesk.faq.match import apply_synonyms

    assert apply_synonyms(["speed", "needed", "leave"]) == ["velocity", "needed", "leave"]
    assert apply_synonyms(["breaks", "one", "substance"]) == ["decomposition", "one", "substance"]
    assert apply_synonyms(["join", "two"]) == ["combination", "two"]
