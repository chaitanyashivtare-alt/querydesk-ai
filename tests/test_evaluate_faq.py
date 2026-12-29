from app.evaluate_faq import classify


def test_matching_the_expected_faq_is_correct():
    assert classify("What is centripetal force?", "What is centripetal force?") == "correct"


def test_matching_a_different_faq_is_wrong():
    assert classify("What is centripetal force?", "What is escape velocity?") == "wrong match"


def test_no_match_when_one_was_expected_is_missed():
    assert classify("What is centripetal force?", None) == "missed"


def test_no_match_for_an_unrelated_question_is_correct_rejection():
    assert classify(None, None) == "correct rejection"


def test_a_match_for_an_unrelated_question_is_false_match():
    assert classify(None, "What is escape velocity?") == "false match"
