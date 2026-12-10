"""The only module allowed to import the `ollama` package (enforced by a test)."""

from typing import Any

import ollama

from core.llm.types import ChatResult


class OllamaBackend:
    def __init__(self, host: str, api_key: str, timeout_s: float) -> None:
        headers = {"Authorization": f"Bearer {api_key}"} if api_key else None
        self._client = ollama.Client(host=host, headers=headers, timeout=timeout_s)

    def chat(
        self, model: str, messages: list[dict[str, str]], json_schema: dict[str, Any] | None
    ) -> ChatResult:
        resp = self._client.chat(
            model=model,
            messages=messages,
            format=json_schema,
            options={"temperature": 0},
        )
        return ChatResult(
            text=resp.message.content or "",
            input_tokens=resp.prompt_eval_count or 0,
            output_tokens=resp.eval_count or 0,
        )

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        resp = self._client.embed(model=model, input=texts)
        return [list(e) for e in resp.embeddings]
