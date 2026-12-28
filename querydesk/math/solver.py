"""Solve a maths question step by step from textbook passages.

The model writes each step as an explanation plus an expression, such as
"5 * 9.8". The calculator works out every expression. If any step is invalid,
the whole solution is rejected, so the student never sees a wrong number.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from querydesk.answering.llm import LLM
from querydesk.ingestion.models import ChunkRecord

from .calc import CalculationError, evaluate, format_number
from .symbolic import SymbolicError, check_identity, check_solve

MAX_STEPS = 12


@dataclass(frozen=True)
class Step:
    explanation: str
    expression: str | None
    result: str | None  # the calculated value, already formatted
    detail: str | None = None  # checked algebra, shown on its own line


@dataclass(frozen=True)
class Solution:
    steps: tuple[Step, ...]
    final_answer: str
    page_number: int


def build_solve_prompt(question: str, passages: list[ChunkRecord]) -> str:
    numbered = "\n\n".join(
        f"[Passage {number}] (page {chunk.page_number})\n{chunk.text}"
        for number, chunk in enumerate(passages, start=1)
    )
    return (
        "You are a maths tutor for Class 10 students. Solve the student's question using ONLY the passages below, "
        "following the textbook's method and formula.\n"
        "Reply with only JSON in this form:\n"
        '{"steps": [{"explanation": "...", "expression": "5 * 9.8"}], "final_answer": "...", "passage": 1}\n'
        "Each step may use one of these fields instead of \"expression\":\n"
        '- "identity": an equation that is true for every value of the letters, '
        'e.g. "(x - 7)^2 = x^2 - 14*x + 49"\n'
        '- "solve": {"equation": "...", "solve_for": "y", "result": "x - 2"} '
        "where solving the equation for the letter gives the result\n"
        "Rules:\n"
        "- Each step explains one idea in one short sentence.\n"
        "- Put any arithmetic in \"expression\", using only numbers, + - * / ^, brackets and sqrt(...). "
        "Use null when a step has no arithmetic.\n"
        "- Use single lowercase letters for unknowns. Use * for multiplication.\n"
        "- Do not work out the answer yourself. Write the expression and leave out the result.\n"
        "- The last step gives the final answer, with units.\n"
        "- \"passage\" is the number of the passage the formula came from.\n\n"
        f"Passages:\n\n{numbered}\n\nStudent's question: {question}\n"
    )


def _load_object(reply: str) -> dict | None:
    try:
        data = json.loads(reply)
    except json.JSONDecodeError:
        start, end = reply.find("{"), reply.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            data = json.loads(reply[start : end + 1])
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


def _text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _whole_number(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _present(value: object) -> object:
    """Treat null and blank text as missing."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    return value


def _check_algebra_step(raw: dict, explanation: str) -> Step | None:
    """Check an identity or solve step with sympy. None if it is invalid."""
    identity = _present(raw.get("identity"))
    solve = _present(raw.get("solve"))
    try:
        if identity is not None:
            if not isinstance(identity, str) or not check_identity(identity):
                return None
            return Step(explanation, None, None, detail=f"{identity.strip()}  (true for every value)")
        if not isinstance(solve, dict):
            return None
        equation = _text(solve.get("equation"))
        variable = _text(solve.get("solve_for"))
        result = _text(solve.get("result"))
        if equation is None or variable is None or result is None:
            return None
        if not check_solve(equation, variable, result):
            return None
        return Step(explanation, None, None, detail=f"{variable} = {result}  (solving {equation})")
    except SymbolicError:
        return None


def parse_solution(reply: str, passages: list[ChunkRecord]) -> Solution | None:
    """Check the model's reply. Return None unless every step is valid."""
    data = _load_object(reply)
    if data is None:
        return None
    raw_steps = data.get("steps")
    if not isinstance(raw_steps, list) or not 1 <= len(raw_steps) <= MAX_STEPS:
        return None
    final_answer = _text(data.get("final_answer"))
    passage = _whole_number(data.get("passage"))
    if final_answer is None or passage is None or not 1 <= passage <= len(passages):
        return None

    steps: list[Step] = []
    for raw in raw_steps:
        if not isinstance(raw, dict):
            return None
        explanation = _text(raw.get("explanation"))
        if explanation is None:
            return None
        kinds = [name for name in ("expression", "identity", "solve") if _present(raw.get(name)) is not None]
        if len(kinds) > 1:
            return None
        if kinds and kinds[0] != "expression":
            algebra = _check_algebra_step(raw, explanation)
            if algebra is None:
                return None
            steps.append(algebra)
            continue
        expression = _present(raw.get("expression"))
        if expression is None:
            steps.append(Step(explanation, None, None))
            continue
        if not isinstance(expression, str):
            return None
        try:
            result = format_number(evaluate(expression))
        except CalculationError:
            return None
        steps.append(Step(explanation, expression.strip(), result))

    return Solution(
        steps=tuple(steps),
        final_answer=final_answer,
        page_number=passages[passage - 1].page_number,
    )


def solve_math(question: str, passages: list[ChunkRecord], llm: LLM) -> Solution | None:
    """Ask the model for steps and return them only if they all check out."""
    prompt = build_solve_prompt(question, passages)
    ask = getattr(llm, "generate_json", None) or llm.generate
    return parse_solution(ask(prompt), passages)


def format_solution(solution: Solution) -> str:
    """Write the steps as plain text, one step per paragraph, ending with the final answer."""
    lines: list[str] = []
    for number, step in enumerate(solution.steps, start=1):
        lines.append(f"Step {number}: {step.explanation}")
        if step.detail is not None:
            lines.append(f"    {step.detail}")
        elif step.expression is not None and step.result is not None:
            lines.append(f"    {step.expression} = {step.result}")
        lines.append("")
    lines.append(f"Answer: {solution.final_answer}")
    return "\n".join(lines)
