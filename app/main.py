from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from querydesk.answering.ollama import LLMUnavailableError

from .service import Library, Settings, load_library

app = FastAPI(
    title="QueryDesk AI – EduSarthi",
    description="A textbook-grounded multilingual AI learning assistant powered by QueryDesk AI.",
    version="0.1.0",
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    book_id: str | None = None


class BookOut(BaseModel):
    id: str
    title: str
    subject: str


class CitationOut(BaseModel):
    chapter_number: str | None
    chapter_title: str | None
    page_number: int
    chunk_id: str
    text: str


class AskResponse(BaseModel):
    answer: str
    found: bool
    citations: list[CitationOut]
    invalid_citations: list[int]


class LessonOut(BaseModel):
    number: str
    title: str
    passages: int


class QuizQuestionOut(BaseModel):
    question: str
    options: list[str]
    correct_index: int
    page_number: int


class QuizResponse(BaseModel):
    lesson_number: str
    questions: list[QuizQuestionOut]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@lru_cache
def get_answerer() -> Library:
    """Load all books once. Failed loads are not cached, so a fix takes effect on the next request."""
    try:
        return load_library(Settings.from_env())
    except (FileNotFoundError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Textbook data is not ready: {error}. Run ingestion and build_embeddings first.",
        ) from error


def _unknown_book(book_id: str | None) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Book '{book_id}' was not found.")


@app.get("/books", response_model=list[BookOut])
def books(answerer: Library = Depends(get_answerer)) -> list[BookOut]:
    return [BookOut(id=info.id, title=info.title, subject=info.subject) for info in answerer.books()]


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, answerer: Library = Depends(get_answerer)) -> AskResponse:
    try:
        result = answerer.ask(request.question, request.book_id)
    except KeyError as error:
        raise _unknown_book(request.book_id) from error
    except LLMUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return AskResponse(
        answer=result.text,
        found=result.found,
        citations=[
            CitationOut(
                chapter_number=chunk.chapter_number,
                chapter_title=chunk.chapter_title,
                page_number=chunk.page_number,
                chunk_id=chunk.chunk_id,
                text=chunk.text,
            )
            for chunk in result.citations
        ],
        invalid_citations=result.invalid_citations,
    )


@app.get("/lessons", response_model=list[LessonOut])
def lessons(
    book_id: str | None = Query(default=None),
    answerer: Library = Depends(get_answerer),
) -> list[LessonOut]:
    try:
        found = answerer.lessons(book_id)
    except KeyError as error:
        raise _unknown_book(book_id) from error
    return [LessonOut(**lesson) for lesson in found]


@app.get("/quiz/{lesson_number}", response_model=QuizResponse)
def quiz(
    lesson_number: str,
    count: int = Query(default=5, ge=1, le=10),
    book_id: str | None = Query(default=None),
    answerer: Library = Depends(get_answerer),
) -> QuizResponse:
    try:
        questions = answerer.quiz(lesson_number, count, book_id)
    except KeyError as error:
        raise _unknown_book(book_id) from error
    except ValueError as error:
        raise HTTPException(status_code=404, detail=f"Lesson {lesson_number} was not found.") from error
    except LLMUnavailableError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    if not questions:
        raise HTTPException(
            status_code=502,
            detail="The model did not produce any valid questions for this lesson. Try again.",
        )
    return QuizResponse(
        lesson_number=lesson_number,
        questions=[
            QuizQuestionOut(
                question=q.question,
                options=list(q.options),
                correct_index=q.correct_index,
                page_number=q.page_number,
            )
            for q in questions
        ],
    )
