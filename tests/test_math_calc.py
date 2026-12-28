import pytest

from querydesk.math.calc import CalculationError, evaluate, format_number


@pytest.mark.parametrize(
    "expression, expected",
    [
        ("2 + 3 * 4", 14),
        ("(2 + 3) * 4", 20),
        ("2^3", 8),
        ("2 ** 3", 8),
        ("sqrt(16)", 4),
        ("-3 + 5", 2),
        ("6.673e-11 * 2", 1.3346e-10),
        ("5 × 9.8", 49),
        ("10 ÷ 4", 2.5),
    ],
)
def test_allowed_expressions(expression, expected):
    assert evaluate(expression) == pytest.approx(expected)


@pytest.mark.parametrize(
    "expression",
    [
        "1 / 0",
        "__import__('os')",
        "abc + 1",
        "True + 1",
        "(-8) ** (1/3)",
        "9 ** 9 ** 9",
        "sqrt(-4)",
        "",
        "2 +",
        "x = 5",
        "open('f')",
    ],
)
def test_rejected_expressions(expression):
    with pytest.raises(CalculationError):
        evaluate(expression)


def test_whole_numbers_have_no_decimals():
    assert format_number(49.0) == "49"


def test_other_numbers_use_six_significant_figures():
    assert format_number(1 / 3) == "0.333333"
    assert format_number(6.673e-11) == "6.673e-11"
