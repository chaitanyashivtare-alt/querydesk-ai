"""Build the prompt that asks the model to answer only from the textbook passages."""

from __future__ import annotations

from querydesk.ingestion.models import ChunkRecord

# The exact reply the model must give when the passages don't contain the answer.
NOT_IN_TEXTBOOK = "NOT_IN_TEXTBOOK"

INSTRUCTIONS = (
    "You are a study assistant for Class 10 students. "
    "Answer the student's question using ONLY the numbered sources below. "
    "Write the answer in the same language as the student's question: "
    "if the question is in Marathi, answer in Marathi. "
    "Always write a full sentence that answers the question, then cite the source it came from, like [S1]. "
    "Never reply with only a citation. "
    f"If the sources do not contain the answer, reply with exactly {NOT_IN_TEXTBOOK} and nothing else."
)


def build_prompt(question: str, sources: list[ChunkRecord]) -> str:
    blocks = []
    for number, chunk in enumerate(sources, start=1):
        lesson = f"lesson {chunk.chapter_number}" if chunk.chapter_number else "lesson unknown"
        blocks.append(f"[S{number}] ({lesson}, page {chunk.page_number})\n{chunk.text}")
    return (
        f"{INSTRUCTIONS}\n\nSources:\n\n"
        + "\n\n".join(blocks)
        + f"\n\nStudent's question: {question}\n\nAnswer:"
    )
