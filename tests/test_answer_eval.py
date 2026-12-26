import pytest

pytest.importorskip("httpx")

from app.evaluate_answers import score  # noqa: E402


def test_correct_citation_is_ok():
    assert score(True, {27}, (27, 28)) == "OK"


def test_citation_outside_expected_pages_is_wrong_page():
    assert score(True, {12}, (27, 28)) == "WRONG PAGE"


def test_fallback_is_not_found_even_with_citations():
    assert score(False, {27}, (27,)) == "NOT FOUND"


def test_no_citations_but_found_is_wrong_page():
    assert score(True, set(), (27,)) == "WRONG PAGE"


from app.evaluate_answers import has_content  # noqa: E402


def test_citation_only_answer_has_no_content():
    assert not has_content("[S1]")
    assert not has_content("[S1] (lesson 2, page 27)")


def test_real_sentence_has_content():
    assert has_content("Newton was born in England in 1642 [S1].")


def test_short_number_answer_has_content():
    assert has_content("7 [S1]")
