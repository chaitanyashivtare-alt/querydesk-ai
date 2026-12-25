import json

import pytest

httpx = pytest.importorskip("httpx")

from querydesk.answering.ollama import LLMUnavailableError, OllamaLLM  # noqa: E402


def make_llm(handler) -> OllamaLLM:
    """Build the client against a fake server, so no real Ollama is needed."""
    client = httpx.Client(base_url="http://localhost:11434", transport=httpx.MockTransport(handler))
    return OllamaLLM("llama3.2:3b", client=client)


def test_request_asks_for_one_complete_reply_at_low_temperature():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"response": "Mendeleev [S1]."})

    text = make_llm(handler).generate("What is X?")

    assert text == "Mendeleev [S1]."
    assert seen["path"] == "/api/generate"
    assert seen["body"]["model"] == "llama3.2:3b"
    assert seen["body"]["prompt"] == "What is X?"
    assert seen["body"]["stream"] is False
    assert seen["body"]["options"]["temperature"] == 0


def test_server_not_running_gives_a_helpful_message():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    with pytest.raises(LLMUnavailableError, match="not running"):
        make_llm(handler).generate("q")


def test_missing_model_gives_a_pull_hint():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"error": "model not found"})

    with pytest.raises(LLMUnavailableError, match="ollama pull llama3.2:3b"):
        make_llm(handler).generate("q")
