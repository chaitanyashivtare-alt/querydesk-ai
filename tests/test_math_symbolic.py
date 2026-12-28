import json

import pytest

from querydesk.ingestion.models import ChunkRecord
from querydesk.math.symbolic import SymbolicError, check_identity, check_solve
from querydesk.math.solver import format_solution, parse_solution

PROOF_EQUATION = "(x - 7)^2 + (y - 1)^2 = (x - 3)^2 + (y - 5)^2"


def passage(page: int) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"maths-p{page:03d}-c00",
        source="maths.pdf",
        chapter_number="7",
        chapter_title="Coordinate Geometry",
        page_number=page,
        chunk_index=0,
        text="Distance between two points.",
    )


PASSAGES = [passage(40)]


# --- Rejections: these do not need sympy, because the text is refused first. ---


@pytest.mark.parametrize(
    "text",
    [
        "__import__('os') = 1",
        "os.system('ls') = 0",
        "X = 1",  # uppercase letters are not allowed
        "x + y",  # no '='
        "x = 1 = 2",  # two '='
        "x < 1",
        "x ** 1000 = 0",  # exponent too large
        "lambda: x = 0",
    ],
)
def test_unsafe_or_malformed_algebra_is_rejected(text):
    with pytest.raises(SymbolicError):
        check_identity(text)


def test_solve_rejects_variable_that_is_not_a_letter():
    with pytest.raises(SymbolicError):
        check_solve("x = 2", "xy", "2")


# --- Real checks: need sympy, skipped when it is not installed. ---


def test_identity_for_expanding_a_bracket_is_true():
    pytest.importorskip("sympy")
    assert check_identity("(x - 7)^2 = x^2 - 14*x + 49") is True


def test_wrong_identity_is_false():
    pytest.importorskip("sympy")
    assert check_identity("(x + 1)^2 = x^2 + 1") is False


def test_solving_the_proof_equation_gives_y_equals_x_minus_2():
    pytest.importorskip("sympy")
    assert check_solve(PROOF_EQUATION, "y", "x - 2") is True


def test_wrong_solution_is_false():
    pytest.importorskip("sympy")
    assert check_solve(PROOF_EQUATION, "y", "x + 2") is False


def test_solve_rejects_result_that_contains_the_variable():
    pytest.importorskip("sympy")
    with pytest.raises(SymbolicError):
        check_solve(PROOF_EQUATION, "y", "y - 2")


def test_solve_rejects_variable_missing_from_equation():
    pytest.importorskip("sympy")
    with pytest.raises(SymbolicError):
        check_solve("x = 2", "y", "2")


# --- Whole-solution tests through the solver. ---


def _solution_reply(steps) -> str:
    return json.dumps({"steps": steps, "final_answer": "y = x - 2", "passage": 1})


def test_proof_solution_with_identity_and_solve_steps_is_accepted():
    pytest.importorskip("sympy")
    reply = _solution_reply(
        [
            {
                "explanation": "Expand both squares on the left.",
                "identity": "(x - 7)^2 + (y - 1)^2 = x^2 - 14*x + y^2 - 2*y + 50",
            },
            {
                "explanation": "Simplify the equation to get y in terms of x.",
                "solve": {"equation": PROOF_EQUATION, "solve_for": "y", "result": "x - 2"},
            },
        ]
    )
    solution = parse_solution(reply, PASSAGES)
    assert solution is not None
    assert solution.page_number == 40
    text = format_solution(solution)
    assert "y = x - 2  (solving" in text
    assert "true for every value" in text


def test_one_wrong_algebra_step_rejects_the_whole_solution():
    pytest.importorskip("sympy")
    reply = _solution_reply(
        [
            {"explanation": "Equate the squared distances.", "identity": PROOF_EQUATION},
            {
                "explanation": "Wrong simplification.",
                "solve": {"equation": PROOF_EQUATION, "solve_for": "y", "result": "x + 2"},
            },
        ]
    )
    assert parse_solution(reply, PASSAGES) is None


def test_step_with_two_kinds_of_work_is_rejected():
    reply = _solution_reply(
        [{"explanation": "Mixed.", "expression": "2 * 3", "identity": "x = x"}]
    )
    assert parse_solution(reply, PASSAGES) is None


def test_plain_calculation_steps_still_work():
    reply = _solution_reply([{"explanation": "Multiply.", "expression": "5 * 9.8"}])
    solution = parse_solution(reply, PASSAGES)
    assert solution is not None
    assert solution.steps[0].result == "49"
