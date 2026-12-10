import hashlib
from typing import Any

from core.llm.types import ChatResult


class FakeBackend:
    """Deterministic backend for tests. No network."""

    def __init__(self, replies: list[str] | None = None) -> None:
        self.replies = list(replies or [])
        self.chat_calls: list[dict[str, Any]] = []
        self.embed_calls: list[list[str]] = []

    def chat(
        self, model: str, messages: list[dict[str, str]], json_schema: dict[str, Any] | None
    ) -> ChatResult:
        self.chat_calls.append({"model": model, "messages": messages, "schema": json_schema})
        text = self.replies.pop(0) if self.replies else "{}"
        return ChatResult(text=text, input_tokens=10, output_tokens=5)

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        self.embed_calls.append(texts)
        out = []
        for t in texts:
            h = hashlib.sha256(t.encode()).digest()
            out.append([b / 255 for b in h[:8]])
        return out
