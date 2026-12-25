from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from querydesk.answering.ollama import LLMUnavailableError

from .service import Settings, TextbookAnswerer, load_answerer

app = FastAPI(
    title="QueryDesk AI – EduSarthi",
    description="A textbook-grounded multilingual AI learning assistant powered by QueryDesk AI.",
    version="0.1.0",
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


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


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@lru_cache
def get_answerer() -> TextbookAnswerer:
    """Load the textbook data once. Failed loads are not cached, so a fix takes effect on the next request."""
    try:
        return load_answerer(Settings.from_env())
    except (FileNotFoundError, ValueError) as error:
        raise HTTPException(
            status_code=503,
            detail=f"Textbook data is not ready: {error}. Run ingestion and build_embeddings first.",
        ) from error


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest, answerer: TextbookAnswerer = Depends(get_answerer)) -> AskResponse:
    try:
        result = answerer.ask(request.question)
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
