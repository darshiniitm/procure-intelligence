from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ChatResult:
    text: str
    input_tokens: int
    output_tokens: int


class LLMBackend(Protocol):
    def chat(
        self, model: str, messages: list[dict[str, str]], json_schema: dict[str, Any] | None
    ) -> ChatResult: ...

    def embed(self, model: str, texts: list[str]) -> list[list[float]]: ...


@dataclass(frozen=True)
class CallRecord:
    purpose: str
    model: str
    prompt_version: str
    input_tokens: int
    output_tokens: int
    latency_ms: int
    status: str  # ok | cached | invalid_json | error
    request_hash: str


CallRecorder = Callable[[CallRecord], None]


class LLMError(Exception):
    pass


class LLMValidationError(LLMError):
    """Model output failed schema validation after the retry. Route the item to review."""
