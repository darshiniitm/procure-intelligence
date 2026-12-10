"""Single entry point for all LLM use: complete() and embed()."""

import hashlib
import json
import threading
import time
from typing import TypeVar, overload

from pydantic import BaseModel, ValidationError

from core.config import Settings, get_settings
from core.llm.types import CallRecord, CallRecorder, LLMBackend, LLMError, LLMValidationError

T = TypeVar("T", bound=BaseModel)

# Which model tier each purpose uses. Unknown purposes are rejected so tiers stay deliberate.
PURPOSE_TIER = {
    "column_mapping": "strong",
    "pdf_extraction": "strong",
    "text_to_sql": "strong",
    "classification": "fast",
    "supplier_match": "fast",
    "opportunity_rationale": "fast",
    "smoke": "fast",
}


class LLMClient:
    def __init__(
        self,
        backend: LLMBackend,
        settings: Settings | None = None,
        recorder: CallRecorder | None = None,
    ) -> None:
        self._backend = backend
        self._s = settings or get_settings()
        self._record = recorder or (lambda _r: None)
        self._cache: dict[str, str] = {}  # in-process only: payloads are never persisted
        self._lock = threading.Lock()
        self._last_call = 0.0

    def _model(self, purpose: str) -> str:
        tier = PURPOSE_TIER.get(purpose)
        if tier is None:
            raise LLMError(f"unknown LLM purpose: {purpose}")
        model = self._s.llm_model_strong if tier == "strong" else self._s.llm_model_fast
        if not model:
            raise LLMError(f"no model configured for tier '{tier}' (purpose {purpose})")
        return model

    def _throttle(self) -> None:
        gap = self._s.llm_min_interval_s
        if gap <= 0:
            return
        with self._lock:
            wait = self._last_call + gap - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            self._last_call = time.monotonic()

    @overload
    def complete(
        self,
        purpose: str,
        messages: list[dict[str, str]],
        schema: type[T],
        prompt_version: str = ...,
    ) -> T: ...
    @overload
    def complete(
        self,
        purpose: str,
        messages: list[dict[str, str]],
        schema: None = None,
        prompt_version: str = ...,
    ) -> str: ...
    def complete(
        self,
        purpose: str,
        messages: list[dict[str, str]],
        schema: type[T] | None = None,
        prompt_version: str = "unversioned",
    ) -> T | str:
        model = self._model(purpose)
        json_schema = schema.model_json_schema() if schema else None
        key = hashlib.sha256(
            json.dumps([model, messages, json_schema, prompt_version], sort_keys=True).encode()
        ).hexdigest()

        def rec(status: str, i: int = 0, o: int = 0, ms: int = 0) -> None:
            self._record(CallRecord(purpose, model, prompt_version, i, o, ms, status, key))

        if key in self._cache:
            rec("cached")
            return self._parse(schema, self._cache[key])

        convo = list(messages)
        for attempt in (1, 2):
            self._throttle()
            t0 = time.monotonic()
            try:
                res = self._backend.chat(model, convo, json_schema)
            except Exception as e:
                rec("error", ms=int((time.monotonic() - t0) * 1000))
                raise LLMError(f"LLM call failed: {type(e).__name__}") from e
            ms = int((time.monotonic() - t0) * 1000)
            try:
                parsed = self._parse(schema, res.text)
            except (ValidationError, ValueError) as err:
                rec("invalid_json", res.input_tokens, res.output_tokens, ms)
                if attempt == 2:
                    raise LLMValidationError(f"invalid output for {purpose}") from err
                convo = [
                    *messages,
                    {"role": "assistant", "content": res.text},
                    {
                        "role": "user",
                        "content": "That was not valid for the required JSON schema "
                        f"({str(err)[:300]}). Reply again with valid JSON only.",
                    },
                ]
                continue
            rec("ok", res.input_tokens, res.output_tokens, ms)
            self._cache[key] = res.text
            return parsed
        raise AssertionError("unreachable")

    @staticmethod
    def _parse(schema: type[T] | None, text: str) -> T | str:
        return schema.model_validate_json(text) if schema else text

    def embed(self, texts: list[str]) -> list[list[float]]:
        model = self._s.embed_model
        if not model:
            raise LLMError("EMBED_MODEL is not configured")
        if not texts:
            return []
        key = hashlib.sha256(json.dumps([model, texts]).encode()).hexdigest()
        self._throttle()
        t0 = time.monotonic()
        try:
            vecs = self._backend.embed(model, texts)
        except Exception as e:
            self._record(CallRecord("embedding", model, "-", 0, 0, 0, "error", key))
            raise LLMError(f"embedding call failed: {type(e).__name__}") from e
        ms = int((time.monotonic() - t0) * 1000)
        self._record(CallRecord("embedding", model, "-", 0, 0, ms, "ok", key))
        return vecs


def build_default_client(recorder: CallRecorder | None = None) -> LLMClient:
    from core.llm.ollama_backend import OllamaBackend

    s = get_settings()
    backend = OllamaBackend(s.ollama_host, s.ollama_api_key, s.llm_timeout_s)
    return LLMClient(backend, s, recorder)
