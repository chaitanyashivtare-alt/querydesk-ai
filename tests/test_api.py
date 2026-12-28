import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, get_answerer  # noqa: E402
from app.service import BookInfo  # noqa: E402
from querydesk.answering.answer import FALLBACK_TEXT, Answer  # noqa: E402
from querydesk.answering.ollama import LLMUnavailableError  # noqa: E402
from querydesk.ingestion.models import ChunkRecord  # noqa: E402
from querydesk.quiz.generate import QuizQuestion  # noqa: E402

CHUNK = ChunkRecord(
    chunk_id="sci-p027-c04",
    source="sci.pdf",
    chapter_number="2",
    chapter_title="Periodic Classification of Element",
    page_number=27,
    chunk_index=4,
    text="Mendeleev arranged the elements by atomic mass.",
)


class FakeAnswerer:
    def __init__(self, result=None, error=None, quiz_result=None, quiz_error=None) -> None:
        self.result = result
        self.error = error
        self.quiz_result = quiz_result
        self.quiz_error = quiz_error

    def ask(self, question: str, book_id: str | None = None) -> Answer:
        if self.error:
            raise self.error
        return self.result

    def books(self):
        return [BookInfo(id="science", title="Science", subject="science")]

    def lessons(self, book_id: str | None = None) -> list[dict]:
        return [{"number": "2", "title": "Periodic Classification of Element", "passages": 1}]

    def quiz(self, lesson_number: str, count: int, book_id: str | None = None):
        if self.quiz_error:
            raise self.quiz_error
        return self.quiz_result


QUIZ_QUESTION = QuizQuestion(
    question="What did Mendeleev arrange the elements by?",
    options=("Atomic mass", "Colour", "Density", "Melting point"),
    correct_index=0,
    lesson_number="2",
    page_number=27,
)


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def use(answerer):
    app.dependency_overrides[get_answerer] = lambda: answerer


def test_health_still_works(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_answer_with_citation_metadata(client):
    use(FakeAnswerer(Answer(text="Mendeleev arranged elements by mass [S1].", found=True, citations=[CHUNK])))

    body = client.post("/ask", json={"question": "How were elements arranged?"}).json()

    assert body["found"] is True
    assert body["answer"].startswith("Mendeleev")
    assert body["citations"][0]["page_number"] == 27
    assert body["citations"][0]["chapter_number"] == "2"
    assert body["invalid_citations"] == []


def test_fallback_answer_has_no_citations(client):
    use(FakeAnswerer(Answer(text=FALLBACK_TEXT, found=False)))

    body = client.post("/ask", json={"question": "What is the capital of France?"}).json()

    assert body["found"] is False
    assert body["citations"] == []


def test_question_that_is_too_short_is_rejected(client):
    use(FakeAnswerer(Answer(text="x", found=False)))
    assert client.post("/ask", json={"question": "hi"}).status_code == 422


def test_local_model_not_running_gives_503(client):
    use(FakeAnswerer(error=LLMUnavailableError("Ollama is not running.")))

    response = client.post("/ask", json={"question": "How were elements arranged?"})

    assert response.status_code == 503
    assert "Ollama is not running" in response.json()["detail"]


def test_lessons_lists_chapters(client):
    use(FakeAnswerer())
    body = client.get("/lessons").json()
    assert body == [{"number": "2", "title": "Periodic Classification of Element", "passages": 1}]


def test_quiz_returns_questions_without_source_text(client):
    use(FakeAnswerer(quiz_result=[QUIZ_QUESTION]))

    response = client.get("/quiz/2?count=3")

    assert response.status_code == 200
    body = response.json()
    assert body["lesson_number"] == "2"
    assert body["questions"] == [
        {
            "question": "What did Mendeleev arrange the elements by?",
            "options": ["Atomic mass", "Colour", "Density", "Melting point"],
            "correct_index": 0,
            "page_number": 27,
        }
    ]


def test_quiz_unknown_lesson_gives_404(client):
    use(FakeAnswerer(quiz_error=ValueError("No passages found for lesson 9.")))
    assert client.get("/quiz/9").status_code == 404


def test_quiz_with_no_valid_questions_gives_502(client):
    use(FakeAnswerer(quiz_result=[]))
    assert client.get("/quiz/2").status_code == 502


def test_quiz_model_not_running_gives_503(client):
    use(FakeAnswerer(quiz_error=LLMUnavailableError("Ollama is not running.")))
    assert client.get("/quiz/2").status_code == 503


def test_quiz_count_out_of_range_is_rejected(client):
    use(FakeAnswerer(quiz_result=[QUIZ_QUESTION]))
    assert client.get("/quiz/2?count=0").status_code == 422
    assert client.get("/quiz/2?count=11").status_code == 422


def test_books_lists_available_books(client):
    use(FakeAnswerer())
    body = client.get("/books").json()
    assert body == [{"id": "science", "title": "Science", "subject": "science"}]


def test_unknown_book_gives_404():
    class UnknownBookAnswerer(FakeAnswerer):
        def ask(self, question, book_id=None):
            raise KeyError(book_id)

    app.dependency_overrides[get_answerer] = lambda: UnknownBookAnswerer()
    client = TestClient(app)
    response = client.post("/ask", json={"question": "How were elements arranged?", "book_id": "nope"})
    app.dependency_overrides.clear()
    assert response.status_code == 404
