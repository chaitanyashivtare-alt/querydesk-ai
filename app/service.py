"""Connects the web API to the answering pipeline.

Books are listed in books.json (path set by EDUSARTHI_BOOKS). Each book has its
own chunks and vectors. If books.json is missing, the single book named by the
EDUSARTHI_CHUNKS and EDUSARTHI_VECTORS variables is used, as before.

Textbook data and embedding models are loaded once, on the first question,
and then reused.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from querydesk.answering.answer import FALLBACK_TEXT, Answer, answer_question
from querydesk.answering.llm import LLM
from querydesk.answering.ollama import OllamaLLM
from querydesk.ingestion.models import ChunkRecord
from querydesk.math.solver import format_solution, solve_math
from querydesk.quiz.generate import QuizQuestion, generate_quiz
from querydesk.retrieval.embeddings import Embedder, FastEmbedEmbedder
from querydesk.retrieval.search import retrieve
from querydesk.retrieval.store import load_chunks
from querydesk.retrieval.vector_store import load_vectors

MATHS_SUBJECT = "maths"
MATHS_PASSAGES = 3


@dataclass(frozen=True)
class Settings:
    books_path: Path
    chunks_path: Path
    vectors_path: Path
    cache_dir: Path
    ollama_model: str
    top_k: int

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            books_path=Path(os.getenv("EDUSARTHI_BOOKS", "books.json")),
            chunks_path=Path(os.getenv("EDUSARTHI_CHUNKS", "data/processed/sci/chunks.json")),
            vectors_path=Path(os.getenv("EDUSARTHI_VECTORS", "data/processed/sci/vectors_e5.json")),
            cache_dir=Path(os.getenv("EDUSARTHI_CACHE", "data/model_cache")),
            ollama_model=os.getenv("EDUSARTHI_OLLAMA_MODEL", "qwen2.5:7b"),
            top_k=int(os.getenv("EDUSARTHI_TOP_K", "5")),
        )


class TextbookAnswerer:
    """Holds one book's chunks and vectors. Answers questions and builds quizzes from it."""

    def __init__(
        self,
        chunks: list[ChunkRecord],
        vectors_by_id: dict[str, list[float]],
        embedder: Embedder,
        llm: LLM,
        top_k: int,
        subject: str = "general",
    ) -> None:
        self._chunks = chunks
        self._vectors_by_id = vectors_by_id
        self._embedder = embedder
        self._llm = llm
        self._top_k = top_k
        self._subject = subject

    def _search(self, text: str, count: int):
        return retrieve(
            text,
            self._chunks,
            mode="hybrid",
            top_k=count,
            vectors_by_id=self._vectors_by_id,
            embedder=self._embedder,
        )

    def ask(self, question: str) -> Answer:
        if self._subject == MATHS_SUBJECT:
            return self._solve(question)
        return answer_question(question, self._search, self._llm, top_k=self._top_k)

    def _solve(self, question: str) -> Answer:
        """Solve a maths question step by step. If the steps don't check out, give the fallback."""
        sources = [hit.chunk for hit in self._search(question, MATHS_PASSAGES)]
        if not sources:
            return Answer(text=FALLBACK_TEXT, found=False)
        solution = solve_math(question, sources, self._llm)
        if solution is None:
            return Answer(text=FALLBACK_TEXT, found=False)
        cited = [chunk for chunk in sources if chunk.page_number == solution.page_number][:1]
        return Answer(text=format_solution(solution), found=True, citations=cited)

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


@dataclass(frozen=True)
class BookInfo:
    id: str
    title: str
    subject: str


class Library:
    """All loaded books. Requests name a book by id; without one, the first book is used."""

    def __init__(self, books: list[tuple[BookInfo, TextbookAnswerer]]) -> None:
        if not books:
            raise ValueError("No books are loaded.")
        self._books = {info.id: (info, answerer) for info, answerer in books}
        self._default_id = books[0][0].id

    def books(self) -> list[BookInfo]:
        return [info for info, _ in self._books.values()]

    def _get(self, book_id: str | None) -> TextbookAnswerer:
        key = book_id or self._default_id
        if key not in self._books:
            raise KeyError(key)
        return self._books[key][1]

    def ask(self, question: str, book_id: str | None = None) -> Answer:
        return self._get(book_id).ask(question)

    def lessons(self, book_id: str | None = None) -> list[dict]:
        return self._get(book_id).lessons()

    def quiz(self, lesson_number: str, count: int, book_id: str | None = None) -> list[QuizQuestion]:
        return self._get(book_id).quiz(lesson_number, count)


def _read_book_list(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} must contain a list of books.")
    return data


def load_library(settings: Settings) -> Library:
    llm = OllamaLLM(settings.ollama_model)
    embedders: dict[str, Embedder] = {}

    def embedder_for(model_name: str) -> Embedder:
        if model_name not in embedders:
            embedders[model_name] = FastEmbedEmbedder(model_name, cache_dir=settings.cache_dir)
        return embedders[model_name]

    if settings.books_path.exists():
        entries = _read_book_list(settings.books_path)
    else:
        entries = [
            {
                "id": "default",
                "title": "EduSarthi",
                "subject": "science",
                "chunks": str(settings.chunks_path),
                "vectors": str(settings.vectors_path),
            }
        ]

    books: list[tuple[BookInfo, TextbookAnswerer]] = []
    for entry in entries:
        try:
            chunks = load_chunks(Path(entry["chunks"]))
            model_name, vectors_by_id = load_vectors(Path(entry["vectors"]))
        except (FileNotFoundError, ValueError) as error:
            # One missing book should not stop the others from working.
            print(f"Skipping book '{entry.get('id')}': {error}")
            continue
        info = BookInfo(id=entry["id"], title=entry["title"], subject=entry.get("subject", "general"))
        answerer = TextbookAnswerer(
            chunks=chunks,
            vectors_by_id=vectors_by_id,
            embedder=embedder_for(model_name),
            llm=llm,
            top_k=settings.top_k,
            subject=info.subject,
        )
        books.append((info, answerer))
    return Library(books)
