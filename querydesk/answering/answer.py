"""Answer a question from retrieved passages, and refuse when the answer isn't grounded.

An answer is accepted only if it cites at least one passage that was actually
retrieved. Otherwise the student gets the fallback message, even if the model
wrote something. This keeps the answers tied to the textbook.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

from querydesk.ingestion.models import ChunkRecord
from querydesk.retrieval.bm25 import SearchHit

from .llm import LLM
from .prompt import NOT_IN_TEXTBOOK, build_prompt

FALLBACK_TEXT = (
    "I could not find this in the textbook material available. "
    "Try rephrasing the question, or ask your teacher."
)

_CITATION = re.compile(r"\[S(\d+)\]")

# A search function: (question, how many results) -> ranked hits.
SearchFn = Callable[[str, int], list[SearchHit]]


@dataclass(frozen=True)
class Answer:
    text: str
    found: bool
    citations: list[ChunkRecord] = field(default_factory=list)  # passages the answer cites
    invalid_citations: list[int] = field(default_factory=list)  # cited numbers that matched no source


def parse_citations(text: str, source_count: int) -> tuple[list[int], list[int]]:
    """Return ``(valid, invalid)`` source numbers, each listed once, in order of appearance."""
    valid: list[int] = []
    invalid: list[int] = []
    for match in _CITATION.finditer(text):
        number = int(match.group(1))
        if 1 <= number <= source_count:
            if number not in valid:
                valid.append(number)
        elif number not in invalid:
            invalid.append(number)
    return valid, invalid


def answer_question(question: str, search: SearchFn, llm: LLM, top_k: int = 5) -> Answer:
    hits = search(question, top_k)
    sources = [hit.chunk for hit in hits]
    if not sources:
        # Nothing relevant was retrieved, so don't ask the model at all.
        return Answer(text=FALLBACK_TEXT, found=False)

    reply = llm.generate(build_prompt(question, sources)).strip()
    if not reply or NOT_IN_TEXTBOOK in reply:
        return Answer(text=FALLBACK_TEXT, found=False)

    valid, invalid = parse_citations(reply, len(sources))
    if not valid:
        return Answer(text=FALLBACK_TEXT, found=False, invalid_citations=invalid)
    return Answer(
        text=reply,
        found=True,
        citations=[sources[number - 1] for number in valid],
        invalid_citations=invalid,
    )
