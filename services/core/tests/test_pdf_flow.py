import json
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from core.config import Settings
from core.ingest.pdf import PdfPage
from core.llm.client import LLMClient
from core.llm.fake import FakeBackend
from tests.helpers import SAMPLES, hdr, upload
from worker import tasks

EXP = json.loads((SAMPLES / "expected.json").read_text())["scanned_invoice.pdf"]

# What Docling returns for the scanned sample (captured from a real run).
PAGE_MD = """## WAYNE PACKAGING INC

| Description          |   Qty |   Unit Price |   Amount |
|----------------------|-------|--------------|----------|
| Corrugated box 40x30 |   400 |         0.85 |   340.00 |
| Pallet wrap 500mm    |    60 |         6.40 |   384.00 |
| Packing tape 48mm    |   144 |         1.15 |   165.60 |
| Bubble wrap roll 50m |    25 |        18.90 |   472.50 |
| Edge protectors 1m   |   300 |         0.42 |   126.00 |

Total Due (USD)

1,488.10
"""
ROWS = [
    ("Corrugated box 40x30", 400, 0.85, 340.00),
    ("Pallet wrap 500mm", 60, 6.40, 384.00),
    ("Packing tape 48mm", 144, 1.15, 165.60),
    ("Bubble wrap roll 50m", 25, 18.90, 472.50),
    ("Edge protectors 1m", 300, 0.42, 126.00),
]


class FakeExtractor:
    def pages(self, f: Any) -> list[PdfPage]:
        assert f.read(4) == b"%PDF"
        return [PdfPage(1, PAGE_MD)]


def page_json(conf: list[float], total: float | None) -> str:
    return json.dumps(
        {
            "lines": [
                {
                    "supplier": "Wayne Packaging Inc",
                    "description": d,
                    "quantity": q,
                    "unit_price": p,
                    "amount": a,
                    "currency": "USD",
                    "date": "14/03/2026",
                    "invoice_number": "INV-2026-0417",
                    "po_number": "PO-1042",
                    "confidence": c,
                    "source_text": f"{d} | {q} | {p} | {a}",
                }
                for (d, q, p, a), c in zip(ROWS, conf, strict=True)
            ],
            "page_total": total,
        }
    )


def use_llm(monkeypatch: pytest.MonkeyPatch, replies: list[str]) -> None:
    s = Settings(llm_model_strong="m", llm_model_fast="m")
    monkeypatch.setattr(tasks, "_llm_or_none", lambda rec: LLMClient(FakeBackend(replies), s, rec))


def setup(env: Any, tag: bytes, app_url: str) -> tuple[TestClient, dict[str, str], str]:  # noqa: F811
    from api.main import app
    from api.routers import files

    files.defer = lambda *a, **k: None  # type: ignore[assignment]
    c, a = TestClient(app), env["ingest_a"]
    data = (SAMPLES / "scanned_invoice.pdf").read_bytes() + b"\n%" + tag
    r = upload(c, a, "scanned_invoice.pdf", data)
    assert r.status_code == 201, r.text
    return c, a, r.json()["id"]


def db(app_url: str, tenant: str) -> Any:
    conn = create_engine(app_url).connect()
    conn.begin()
    conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant})
    return conn


def test_pdf_clean_extraction(env: Any, app_url: str, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: F811
    c, a, fid = setup(env, b"clean", app_url)
    use_llm(monkeypatch, [page_json([0.95] * 5, 1488.10)])
    tasks.run_pdf(a["tenant_id"], fid, a["user_id"], FakeExtractor())
    d = c.get(f"/files/{fid}", headers=hdr(a)).json()
    assert d["status"] == "done" and d["job"]["status"] == "succeeded"
    conn = db(app_url, a["tenant_id"])
    n, total = conn.execute(
        text("SELECT count(*), sum(amount) FROM spend_line WHERE source_file_id = :f"), {"f": fid}
    ).one()
    assert n == EXP["rows"] and abs(total - Decimal(EXP["total"])) <= Decimal("0.01")
    refs = [
        r[0]
        for r in conn.execute(
            text("SELECT row_ref FROM raw_line WHERE source_file_id = :f ORDER BY row_ref"),
            {"f": fid},
        )
    ]
    assert refs == [f"p1 l{i}" for i in range(1, 6)]  # every line traces to page + line
    assert conn.execute(text("SELECT count(*) FROM review_item")).scalar() == 0
    conn.close()


def test_pdf_low_confidence_and_total_mismatch_go_to_review(
    env: Any,  # noqa: F811
    app_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c, a, fid = setup(env, b"flagged", app_url)
    use_llm(monkeypatch, [page_json([0.95, 0.4, 0.95, 0.95, 0.95], 1500.00)])
    tasks.run_pdf(a["tenant_id"], fid, a["user_id"], FakeExtractor())
    assert c.get(f"/files/{fid}", headers=hdr(a)).json()["status"] == "needs_review"
    conn = db(app_url, a["tenant_id"])
    reasons = sorted(
        r[0]
        for r in conn.execute(
            text("SELECT payload_json->>'reason' FROM review_item WHERE ref_id = :f"), {"f": fid}
        )
    )
    assert reasons == ["lines do not sum to the stated total", "low extraction confidence"]
    conn.close()


def test_pdf_unreadable_page_is_flagged_not_dropped(
    env: Any,  # noqa: F811
    app_url: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    c, a, fid = setup(env, b"garbage", app_url)
    use_llm(monkeypatch, ["not json", "still not json"])
    tasks.run_pdf(a["tenant_id"], fid, a["user_id"], FakeExtractor())
    d = c.get(f"/files/{fid}", headers=hdr(a)).json()
    assert d["status"] == "needs_review" and d["job"]["stats"]["failed_pages"] == [1]


def test_pdf_without_llm_fails_clearly(
    env: Any, app_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:  # noqa: F811
    c, a, fid = setup(env, b"nollm", app_url)
    monkeypatch.setattr(tasks, "_llm_or_none", lambda rec: None)
    tasks.run_pdf(a["tenant_id"], fid, a["user_id"], FakeExtractor())
    d = c.get(f"/files/{fid}", headers=hdr(a)).json()
    assert d["status"] == "failed" and "LLM" in d["job"]["error"]


def test_pdf_arithmetic_mismatch_is_flagged(
    env: Any, app_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An OCR digit error (unit price misread) must not slip through with high confidence."""
    c, a, fid = setup(env, b"arith", app_url)
    page = json.loads(page_json([0.99] * 5, 1488.10))
    page["lines"][2]["unit_price"] = 7.15  # real: 1.15; 144 x 7.15 != 165.60
    use_llm(monkeypatch, [json.dumps(page)])
    tasks.run_pdf(a["tenant_id"], fid, a["user_id"], FakeExtractor())
    d = c.get(f"/files/{fid}", headers=hdr(a)).json()
    assert d["status"] == "needs_review" and d["job"]["stats"]["low_confidence"] == 1
