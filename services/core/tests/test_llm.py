import os
import re
from pathlib import Path

import pytest
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from core.config import Settings
from core.llm.client import LLMClient, build_default_client
from core.llm.fake import FakeBackend
from core.llm.prompt_loader import load_prompt
from core.llm.recorder import db_recorder
from core.llm.types import CallRecord, LLMError, LLMValidationError


class Line(BaseModel):
    product: str
    quantity: int


SETTINGS = Settings(llm_model_fast="fast-m", llm_model_strong="strong-m", embed_model="emb-m")
MSGS = [{"role": "user", "content": "10 hammers"}]


def make(replies: list[str]) -> tuple[LLMClient, FakeBackend, list[CallRecord]]:
    fake, records = FakeBackend(replies), []
    return LLMClient(fake, SETTINGS, records.append), fake, records


def test_structured_ok_and_tier_routing() -> None:
    c, fake, rec = make(['{"product": "hammer", "quantity": 10}'])
    out = c.complete("classification", MSGS, Line, "p-1")
    assert out == Line(product="hammer", quantity=10)
    assert fake.chat_calls[0]["model"] == "fast-m"
    assert fake.chat_calls[0]["schema"]["title"] == "Line"
    c2, fake2, _ = make(['{"product": "x", "quantity": 1}'])
    c2.complete("text_to_sql", MSGS, Line)
    assert fake2.chat_calls[0]["model"] == "strong-m"
    assert [r.status for r in rec] == ["ok"] and rec[0].prompt_version == "p-1"


def test_one_retry_then_success() -> None:
    c, fake, rec = make(["not json", '{"product": "hammer", "quantity": 2}'])
    assert c.complete("classification", MSGS, Line).quantity == 2
    assert len(fake.chat_calls) == 2
    assert [r.status for r in rec] == ["invalid_json", "ok"]


def test_fails_after_one_retry() -> None:
    c, fake, rec = make(["nope", '{"product": 1}'])
    with pytest.raises(LLMValidationError):
        c.complete("classification", MSGS, Line)
    assert len(fake.chat_calls) == 2
    assert [r.status for r in rec] == ["invalid_json", "invalid_json"]


def test_cache_avoids_repeat_call() -> None:
    reply = '{"product": "hammer", "quantity": 10}'
    c, fake, rec = make([reply, reply])
    a = c.complete("classification", MSGS, Line, "p-1")
    b = c.complete("classification", MSGS, Line, "p-1")
    assert a == b and len(fake.chat_calls) == 1
    assert [r.status for r in rec] == ["ok", "cached"]
    c.complete("classification", MSGS, Line, "p-2")  # new prompt version is a new key
    assert len(fake.chat_calls) == 2


def test_unknown_purpose_and_missing_model() -> None:
    c, _, _ = make([])
    with pytest.raises(LLMError):
        c.complete("made_up", MSGS)
    empty = LLMClient(FakeBackend(), Settings(llm_model_fast="", llm_model_strong=""))
    with pytest.raises(LLMError):
        empty.complete("classification", MSGS)


def test_backend_error_is_wrapped_and_recorded() -> None:
    class Boom(FakeBackend):
        def chat(self, *a, **k):  # type: ignore[no-untyped-def]
            raise TimeoutError("secret details")

    records: list[CallRecord] = []
    c = LLMClient(Boom(), SETTINGS, records.append)
    with pytest.raises(LLMError) as e:
        c.complete("classification", MSGS)
    assert "secret details" not in str(e.value) and records[0].status == "error"


def test_embed() -> None:
    c, fake, _ = make([])
    v = c.embed(["a", "b"])
    assert len(v) == 2 and fake.embed_calls == [["a", "b"]]
    assert c.embed([]) == []


def test_prompt_loader_versions() -> None:
    text_, version = load_prompt("smoke")
    assert version == "smoke-1" and "JSON" in text_


def test_only_adapter_module_imports_ollama() -> None:
    root = Path(__file__).parent.parent
    pat = re.compile(r"^\s*(import ollama|from ollama\b)", re.M)
    offenders = [
        str(p.relative_to(root))
        for d in ("core", "api", "worker")
        for p in (root / d).rglob("*.py")
        if pat.search(p.read_text()) and p.name != "ollama_backend.py"
    ]
    assert offenders == []


def test_llm_call_rows_are_tenant_scoped(owner_engine: Engine, app_url: str) -> None:
    with owner_engine.begin() as c:
        ids = [
            str(c.execute(text("INSERT INTO tenant (name) VALUES ('t') RETURNING id")).scalar())
            for _ in range(2)
        ]
    app = create_engine(app_url)
    for tid in ids:
        with app.begin() as c:
            c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tid})
            fake = FakeBackend(['{"product": "p", "quantity": 1}'])
            LLMClient(fake, SETTINGS, db_recorder(c)).complete("classification", MSGS, Line)
    with app.begin() as c:
        c.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": ids[0]})
        rows = c.execute(text("SELECT tenant_id, status FROM llm_call")).all()
    assert [(str(r[0]), r[1]) for r in rows] == [(ids[0], "ok")]
    app.dispose()


@pytest.mark.live
@pytest.mark.skipif(
    not (os.environ.get("OLLAMA_API_KEY") and os.environ.get("LLM_MODEL_FAST")),
    reason="live Ollama smoke test needs OLLAMA_API_KEY and LLM_MODEL_FAST",
)
def test_live_smoke() -> None:
    from core.config import get_settings

    get_settings.cache_clear()
    prompt, version = load_prompt("smoke")
    out = build_default_client().complete(
        "smoke",
        [{"role": "system", "content": prompt}, {"role": "user", "content": "12 steel hammers"}],
        Line,
        version,
    )
    assert out.quantity == 12
