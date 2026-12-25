"""The interface every language model provider must follow."""

from __future__ import annotations

from typing import Protocol


class LLM(Protocol):
    def generate(self, prompt: str) -> str:
        """Send the prompt and return the model's text reply."""
        ...
