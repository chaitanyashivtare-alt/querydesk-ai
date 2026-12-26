"""Check answers to the evaluation questions, using the same path as the web app.

For each question, the answer counts as OK only if it is found and cites at
least one page where the textbook answers the question. Run from the repo folder:

    python -m app.evaluate_answers --questions evaluation/questions.json
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from querydesk.retrieval.evaluate import load_questions

from .service import Settings, load_answerer

PREVIEW_CHARS = 200
MIN_ANSWER_CHARS = 15
_CITATION = re.compile(r"\[S\d+\]|\(lesson [^)]*\)")


def has_content(text: str) -> bool:
    """True if the answer says something besides citations such as [S1]."""
    return len(_CITATION.sub("", text).strip()) >= MIN_ANSWER_CHARS


def score(found: bool, cited_pages: set[int], expected_pages: tuple[int, ...]) -> str:
    """Return OK, WRONG PAGE or NOT FOUND for one answer."""
    if not found:
        return "NOT FOUND"
    if cited_pages & set(expected_pages):
        return "OK"
    return "WRONG PAGE"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check answers to the evaluation questions.")
    parser.add_argument("--questions", type=Path, default=Path("evaluation/questions.json"))
    args = parser.parse_args(argv)

    answerer = load_answerer(Settings.from_env())
    questions = load_questions(args.questions)
    counts = {"OK": 0, "WRONG PAGE": 0, "NOT FOUND": 0, "EMPTY": 0}

    for question in questions:
        result = answerer.ask(question.question)
        cited = {citation.page_number for citation in result.citations}
        status = score(result.found, cited, question.expected_pages)
        if status == "OK" and not has_content(result.text):
            status = "EMPTY"
        counts[status] += 1
        preview = " ".join(result.text.split())[:PREVIEW_CHARS]
        print(f"[{status}] {question.question}")
        print(f"    expected pages {list(question.expected_pages)}, cited {sorted(cited)}")
        print(f"    answer: {preview}\n")

    print(
        f"Total {len(questions)}: OK {counts['OK']}, "
        f"wrong page {counts['WRONG PAGE']}, not found {counts['NOT FOUND']}, "
        f"empty {counts['EMPTY']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
