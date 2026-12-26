"""Generate multiple-choice questions for one lesson from its textbook passages.

The language model is asked for JSON. Every question it returns is checked
here, and any question that fails a check is dropped rather than shown to a
student. Options are shuffled in code so the correct answer is not always A.
"""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass

from querydesk.answering.llm import LLM
from querydesk.ingestion.models import ChunkRecord

OPTION_COUNT = 4
DEFAULT_MAX_PASSAGES = 6  # fewer passages keeps the prompt small enough for a laptop CPU
_JSON_ARRAY = re.compile(r"\[.*\]", re.DOTALL)


@dataclass(frozen=True)
class QuizQuestion:
    question: str
    options: tuple[str, ...]
    correct_index: int
    lesson_number: str
    page_number: int


def lesson_chunks(chunks: list[ChunkRecord], lesson_number: str) -> list[ChunkRecord]:
    """Return the chunks of one lesson in reading order."""
    selected = [chunk for chunk in chunks if chunk.chapter_number == lesson_number]
    return sorted(selected, key=lambda chunk: (chunk.page_number, chunk.chunk_index))


def select_passages(
    chunks: list[ChunkRecord], lesson_number: str, max_passages: int = DEFAULT_MAX_PASSAGES
) -> list[ChunkRecord]:
    """Pick passages spread evenly across the lesson so the quiz covers all of it.

    Raises ValueError if the lesson has no passages.
    """
    if max_passages < 1:
        raise ValueError("max_passages must be at least 1.")
    ordered = lesson_chunks(chunks, lesson_number)
    if not ordered:
        raise ValueError(f"No passages found for lesson {lesson_number}.")
    if len(ordered) <= max_passages:
        return ordered
    step = len(ordered) / max_passages
    return [ordered[int(i * step)] for i in range(max_passages)]


def build_quiz_prompt(passages: list[ChunkRecord], count: int) -> str:
    numbered = "\n\n".join(
        f"[Passage {number}] (page {chunk.page_number})\n{chunk.text}"
        for number, chunk in enumerate(passages, start=1)
    )
    return (
        "You write multiple-choice questions for a Class 10 student, using only the passages below.\n"
        f"Write exactly {count} questions. Each question has exactly 4 different options and one correct option.\n"
        "Rules:\n"
        "- Each question must be a complete sentence or a question that a student can answer from the passage. "
        "Do not write a topic title or a heading as a question.\n"
        "- The correct option must use the wording or a fact stated in the passage.\n"
        "- The three wrong options must be clearly wrong according to the passage, and must not also be correct.\n"
        "- Do not ask about things the passages do not state. Do not use outside knowledge.\n"
        "- Set \"passage\" to the number of the passage the answer comes from.\n"
        "Reply with only a JSON list, no other text. Each item looks like this:\n"
        '{"question": "...", "options": ["...", "...", "...", "..."], '
        '"correct_index": 0, "passage": 1}\n\n'
        f"Passages:\n\n{numbered}\n"
    )


def _valid_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    return text or None


def _valid_int(value: object) -> int | None:
    # bool is a subclass of int in Python, so reject it explicitly.
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _question_from_item(item: object, passages: list[ChunkRecord]) -> QuizQuestion | None:
    if not isinstance(item, dict):
        return None
    question = _valid_text(item.get("question"))
    options_raw = item.get("options")
    if question is None or not isinstance(options_raw, list) or len(options_raw) != OPTION_COUNT:
        return None
    options = [_valid_text(option) for option in options_raw]
    if any(option is None for option in options):
        return None
    if len({option.casefold() for option in options}) != OPTION_COUNT:
        return None
    # An option that repeats the question is not a real answer choice.
    if question.casefold() in {option.casefold() for option in options}:
        return None
    correct_index = _valid_int(item.get("correct_index"))
    if correct_index is None or not 0 <= correct_index < OPTION_COUNT:
        return None
    passage_number = _valid_int(item.get("passage"))
    if passage_number is None or not 1 <= passage_number <= len(passages):
        return None
    source = passages[passage_number - 1]
    return QuizQuestion(
        question=question,
        options=tuple(options),
        correct_index=correct_index,
        lesson_number=source.chapter_number or "",
        page_number=source.page_number,
    )


def _quiz_items(reply: str) -> list | None:
    """Find the question items in the reply. Accepts a list, a single object, or an object holding a list."""
    # Try the whole reply first. A list-shaped search would wrongly match the
    # "options" array inside a single question object.
    try:
        whole = json.loads(reply)
    except json.JSONDecodeError:
        whole = None
    if isinstance(whole, list):
        return whole
    if isinstance(whole, dict):
        if "question" in whole:
            return [whole]
        for value in whole.values():
            if isinstance(value, list):
                return value
        return None
    # The reply has extra text around the JSON. Take the outermost list.
    match = _JSON_ARRAY.search(reply)
    if match is None:
        return None
    try:
        parsed = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, list) else None


def parse_quiz_reply(reply: str, passages: list[ChunkRecord]) -> list[QuizQuestion]:
    """Turn the model's reply into valid questions. Invalid items are dropped."""
    items = _quiz_items(reply)
    if items is None:
        return []
    questions = [_question_from_item(item, passages) for item in items]
    return [question for question in questions if question is not None]


def shuffle_options(question: QuizQuestion, rng: random.Random) -> QuizQuestion:
    """Randomise option order and move correct_index to match."""
    order = list(range(OPTION_COUNT))
    rng.shuffle(order)
    return QuizQuestion(
        question=question.question,
        options=tuple(question.options[i] for i in order),
        correct_index=order.index(question.correct_index),
        lesson_number=question.lesson_number,
        page_number=question.page_number,
    )


def generate_quiz(
    chunks: list[ChunkRecord],
    lesson_number: str,
    llm: LLM,
    count: int = 5,
    rng: random.Random | None = None,
) -> list[QuizQuestion]:
    """Ask the model for questions about one lesson and return only the valid ones.

    Raises ValueError if the lesson has no passages. Returns an empty list if
    the model produced no valid questions.
    """
    passages = select_passages(chunks, lesson_number)
    prompt = build_quiz_prompt(passages, count)
    # Ask for JSON output when the model client supports it, so the reply always parses.
    ask = getattr(llm, "generate_json", None) or llm.generate
    reply = ask(prompt)
    questions = parse_quiz_reply(reply, passages)[:count]
    shuffler = rng or random.Random()
    return [shuffle_options(question, shuffler) for question in questions]
