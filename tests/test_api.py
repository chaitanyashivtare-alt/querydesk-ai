import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, get_answerer  # noqa: E402
from querydesk.answering.answer import FALLBACK_TEXT, Answer  # noqa: E402
from querydesk.answering.ollama import LLMUnavailableError  # noqa: E402
from querydesk.ingestion.models import ChunkRecord  # noqa: E402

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
    def __init__(self, result=None, error=None) -> None:
        self.result = result
        self.error = error

    def ask(self, question: str) -> Answer:
        if self.error:
            raise self.error
        return self.result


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
