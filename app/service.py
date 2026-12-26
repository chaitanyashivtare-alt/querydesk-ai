"""Connects the web API to the answering pipeline.

Settings come from environment variables, with defaults that match the
commands in the README. The textbook data and the embedding model are loaded
once, on the first question, and then reused.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from querydesk.answering.answer import Answer, answer_question
from querydesk.answering.llm import LLM
from querydesk.answering.ollama import OllamaLLM
from querydesk.retrieval.embeddings import Embedder, FastEmbedEmbedder
from querydesk.retrieval.search import retrieve
from querydesk.retrieval.store import load_chunks
from querydesk.retrieval.vector_store import load_vectors
from querydesk.ingestion.models import ChunkRecord
from querydesk.quiz.generate import QuizQuestion, generate_quiz


@dataclass(frozen=True)
class Settings:
    chunks_path: Path
    vectors_path: Path
    cache_dir: Path
    ollama_model: str
    top_k: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            chunks_path=Path(os.getenv("EDUSARTHI_CHUNKS", "data/processed/sci/chunks.json")),
            vectors_path=Path(os.getenv("EDUSARTHI_VECTORS", "data/processed/sci/vectors_e5.json")),
            cache_dir=Path(os.getenv("EDUSARTHI_CACHE", "data/model_cache")),
            ollama_model=os.getenv("EDUSARTHI_OLLAMA_MODEL", "llama3.2:3b"),
            top_k=int(os.getenv("EDUSARTHI_TOP_K", "5")),
        )


class TextbookAnswerer:
    """Holds the chunks, vectors, embedder and language model, and answers questions."""

    def __init__(
        self,
        chunks: list[ChunkRecord],
        vectors_by_id: dict[str, list[float]],
        embedder: Embedder,
        llm: LLM,
        top_k: int,
    ) -> None:
        self._chunks = chunks
        self._vectors_by_id = vectors_by_id
        self._embedder = embedder
        self._llm = llm
        self._top_k = top_k

    def ask(self, question: str) -> Answer:
        def search(text: str, count: int):
            return retrieve(
                text,
                self._chunks,
                mode="hybrid",
                top_k=count,
                vectors_by_id=self._vectors_by_id,
                embedder=self._embedder,
            )

        return answer_question(question, search, self._llm, top_k=self._top_k)

    def lessons(self) -> list[dict]:
        """List the lessons found in the textbook, in chapter order."""
        titles: dict[str, str] = {}
        counts: dict[str, int] = {}
        for chunk in self._chunks:
            if not chunk.chapter_number:
                continue
            titles.setdefault(chunk.chapter_number, chunk.chapter_title or "")
            counts[chunk.chapter_number] = counts.get(chunk.chapter_number, 0) + 1
        ordered = sorted(titles, key=lambda number: (not number.isdigit(), int(number) if number.isdigit() else 0, number))
        return [
            {"number": number, "title": titles[number], "passages": counts[number]}
            for number in ordered
        ]

    def quiz(self, lesson_number: str, count: int) -> list[QuizQuestion]:
        """Generate valid multiple-choice questions for one lesson. Raises ValueError if the lesson is unknown."""
        return generate_quiz(self._chunks, lesson_number, self._llm, count=count)


def load_answerer(settings: Settings) -> TextbookAnswerer:
    chunks = load_chunks(settings.chunks_path)
    embedding_model, vectors_by_id = load_vectors(settings.vectors_path)
    embedder = FastEmbedEmbedder(embedding_model, cache_dir=settings.cache_dir)
    return TextbookAnswerer(
        chunks=chunks,
        vectors_by_id=vectors_by_id,
        embedder=embedder,
        llm=OllamaLLM(settings.ollama_model),
        top_k=settings.top_k,
    )
