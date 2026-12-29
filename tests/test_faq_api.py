import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main  # noqa: E402
from app.main import app  # noqa: E402
from querydesk.faq.match import Faq, FaqIndex  # noqa: E402


def lower_words(text: str) -> list[str]:
    return text.lower().replace("?", "").split()


FAQS = [
    Faq("faq-001", "What does the split ring do in a motor?", "It reverses the current.", 57,
        lesson_number="4", lesson_title="Effects of electric current"),
]


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "get_faq_index", lambda book_id: FaqIndex(FAQS, preprocess=lower_words))
    yield TestClient(app)


def test_matching_question_returns_stored_answer(client):
    reply = client.post("/faq/ask", json={"question": "What does the split ring do in a motor?", "book_id": "science"})
    body = reply.json()
    assert reply.status_code == 200
    assert body["found"] is True
    assert body["answer"] == "It reverses the current."
    assert body["lesson_number"] == "4"
    assert body["page_number"] == 57


def test_unrelated_question_is_not_found(client):
    reply = client.post("/faq/ask", json={"question": "Who won the cricket match?", "book_id": "science"})
    assert reply.json()["found"] is False


def test_books_without_a_faq_file_never_use_the_faq(client):
    reply = client.post("/faq/ask", json={"question": "What does the split ring do in a motor?", "book_id": "maths"})
    assert reply.json()["found"] is False


def test_every_configured_book_has_a_faq_file():
    import pathlib

    for book_id, path in main.FAQ_FILES.items():
        assert pathlib.Path(path).exists(), f"{book_id}: {path} is missing"


def test_history_and_geography_use_their_own_faq(monkeypatch):
    seen = []

    def fake(book_id):
        seen.append(book_id)
        return FaqIndex(FAQS, preprocess=lower_words)

    monkeypatch.setattr(main, "get_faq_index", fake)
    client = TestClient(app)
    client.post("/faq/ask", json={"question": "What does the split ring do in a motor?", "book_id": "history"})
    client.post("/faq/ask", json={"question": "What does the split ring do in a motor?", "book_id": "geography"})
    assert seen == ["history", "geography"]


def test_missing_book_id_never_uses_the_faq(client):
    reply = client.post("/faq/ask", json={"question": "What does the split ring do in a motor?"})
    assert reply.json()["found"] is False
