"""A local language model, run by Ollama on your own computer.

Ollama runs a small HTTP server on your laptop. We send it the prompt with a
POST request and read the reply from the "response" field. No text leaves
your computer.
"""

from __future__ import annotations

import httpx

DEFAULT_URL = "http://localhost:11434"


class LLMUnavailableError(RuntimeError):
    """The local model server is not running, or it could not answer."""


class OllamaLLM:
    def __init__(
        self,
        model: str,
        base_url: str = DEFAULT_URL,
        timeout: float = 300.0,
        client: httpx.Client | None = None,
    ) -> None:
        # A small local model can take a minute or more to answer on a laptop.
        self.model = model
        self._client = client or httpx.Client(base_url=base_url, timeout=timeout)

    def generate(self, prompt: str) -> str:
        return self._send(prompt, json_mode=False)

    def generate_json(self, prompt: str) -> str:
        """Like generate, but Ollama guarantees the reply is valid JSON."""
        return self._send(prompt, json_mode=True)

    def _send(self, prompt: str, json_mode: bool) -> str:
        body = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,  # return one complete reply, not a stream of pieces
            "options": {"temperature": 0},  # same question, same answer every time
        }
        if json_mode:
            body["format"] = "json"
        try:
            response = self._client.post("/api/generate", json=body)
            response.raise_for_status()
        except httpx.TimeoutException as error:
            raise LLMUnavailableError(
                "The local model took too long to answer. Try again, or ask for fewer questions."
            ) from error
        except httpx.ConnectError as error:
            raise LLMUnavailableError(
                "Ollama is not running. Start the Ollama app, then try again."
            ) from error
        except httpx.HTTPStatusError as error:
            raise LLMUnavailableError(
                f"Ollama returned status {error.response.status_code}. "
                f"Check that the model is downloaded: ollama pull {self.model}"
            ) from error
        return response.json()["response"]
