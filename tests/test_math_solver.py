import json

from querydesk.ingestion.models import ChunkRecord
from querydesk.math.solver import build_solve_prompt, format_solution, parse_solution, solve_math


def passage(page: int) -> ChunkRecord:
    return ChunkRecord(
        chunk_id=f"maths-p{page:03d}-c00",
        source="maths.pdf",
        chapter_number="1",
        chapter_title="Force",
        page_number=page,
        chunk_index=0,
        text="F = m × a",
    )


PASSAGES = [passage(12), passage(13)]


def reply(**overrides) -> str:
    data = {
        "steps": [
            {"explanation": "Use F = m × a.", "expression": None},
            {"explanation": "Substitute m = 5 kg and a = 9.8 m/s².", "expression": "5 * 9.8"},
        ],
        "final_answer": "The force is 49 N.",
        "passage": 1,
    }
    data.update(overrides)
    return json.dumps(data)


class FakeJsonLLM:
    def __init__(self, text: str) -> None:
        self.text = text

    def generate_json(self, prompt: str) -> str:
        return self.text


def test_valid_solution_gets_calculated_results_and_page():
    solution = parse_solution(reply(), PASSAGES)
    assert solution is not None
    assert solution.steps[0].result is None
    assert solution.steps[1].result == "49"
    assert solution.page_number == 12
    assert solution.final_answer == "The force is 49 N."


def test_any_invalid_step_rejects_the_whole_solution():
    bad = reply(steps=[{"explanation": "Compute.", "expression": "1 / 0"}])
    assert parse_solution(bad, PASSAGES) is None


def test_model_written_result_is_not_trusted():
    # The model must not include the result. Anything that isn't an expression is rejected.
    bad = reply(steps=[{"explanation": "Compute.", "expression": "5 * 9.8 = 49"}])
    assert parse_solution(bad, PASSAGES) is None


def test_bad_passage_number_is_rejected():
    assert parse_solution(reply(passage=5), PASSAGES) is None


def test_missing_final_answer_is_rejected():
    assert parse_solution(reply(final_answer=""), PASSAGES) is None


def test_no_steps_is_rejected():
    assert parse_solution(reply(steps=[]), PASSAGES) is None


def test_too_many_steps_is_rejected():
    steps = [{"explanation": f"Step {i}.", "expression": None} for i in range(13)]
    assert parse_solution(reply(steps=steps), PASSAGES) is None


def test_reply_with_extra_text_is_accepted():
    assert parse_solution("Here you go: " + reply() + " Hope it helps.", PASSAGES) is not None


def test_not_json_is_rejected():
    assert parse_solution("The force is 49 N.", PASSAGES) is None


def test_solve_math_uses_json_mode():
    solution = solve_math("What is the force on a 5 kg object with acceleration 9.8?", PASSAGES, FakeJsonLLM(reply()))
    assert solution is not None
    assert solution.steps[1].result == "49"


def test_prompt_contains_passages_and_rules():
    prompt = build_solve_prompt("What is F?", PASSAGES)
    assert "[Passage 1] (page 12)" in prompt
    assert "Do not work out the answer yourself" in prompt


def test_format_solution_shows_each_step_and_the_answer():
    solution = parse_solution(reply(), PASSAGES)
    text = format_solution(solution)
    assert "Step 1: Use F = m × a." in text
    assert "    5 * 9.8 = 49" in text
    assert text.endswith("Answer: The force is 49 N.")
