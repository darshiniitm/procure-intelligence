import json
import os
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from tests.helpers import SAMPLES, hdr, upload
from worker import tasks

EXPECTED = {
    k: v
    for k, v in json.loads((SAMPLES / "expected.json").read_text()).items()
    if not k.endswith(".pdf")
}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, list[tuple[str, dict[str, Any]]]]:
    from api.main import app
    from api.routers import files

    deferred: list[tuple[str, dict[str, Any]]] = []
    monkeypatch.setattr(files, "defer", lambda name, **kw: deferred.append((name, kw)))
    return TestClient(app), deferred


def sums(conn: Any, file_id: str) -> tuple[int, Decimal, Decimal]:
    r = conn.execute(
        text(
            "SELECT count(*), sum(amount), sum(amount_base) FROM spend_line WHERE source_file_id = :f"
        ),
        {"f": file_id},
    ).one()
    return r[0], r[1], r[2]


@pytest.mark.parametrize("name", list(EXPECTED))
def test_end_to_end(env: Any, client: Any, app_url: str, name: str) -> None:
    c, deferred = client
    a = env["ingest_a"]
    r = upload(c, a, name)
    assert r.status_code == 201 and not r.json()["duplicate"]
    fid = r.json()["id"]
    assert deferred[-1][0] == "analyze_file"

    tasks.run_analyze(a["tenant_id"], fid, a["user_id"])  # what the worker would do
    assert c.get(f"/files/{fid}", headers=hdr(a)).json()["status"] == "awaiting_mapping"
    pv = c.get(f"/files/{fid}/preview", headers=hdr(a)).json()
    assert pv["mapping"]["fields"]["supplier"] and pv["mapping"]["fields"]["amount"]

    # bad mapping is rejected; the proposed one is accepted
    bad = {**pv["mapping"], "fields": {**pv["mapping"]["fields"], "amount": "No Such Col"}}
    assert c.post(f"/files/{fid}/mapping", json=bad, headers=hdr(a)).status_code == 422
    assert c.post(f"/files/{fid}/mapping", json=pv["mapping"], headers=hdr(a)).status_code == 202
    assert deferred[-1][0] == "import_file"
    tasks.run_import(a["tenant_id"], fid, a["user_id"])

    detail = c.get(f"/files/{fid}", headers=hdr(a)).json()
    assert detail["status"] == "done" and detail["job"]["status"] == "succeeded"
    exp = EXPECTED[name]
    app = create_engine(app_url)
    with app.begin() as conn:
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": a["tenant_id"]})
        n, total, total_base = sums(conn, fid)
        assert n == exp["rows"]
        assert abs(total - Decimal(exp["total"])) <= Decimal("0.01")
        rate = conn.execute(
            text("SELECT usd_per_unit FROM fx_rate WHERE currency = :c"), {"c": exp["currency"]}
        ).scalar()
        assert abs(total_base - total * rate) <= Decimal("0.05")
        orphans = conn.execute(
            text(
                "SELECT count(*) FROM spend_line s LEFT JOIN raw_line r ON r.id = s.raw_line_id "
                "WHERE s.source_file_id = :f AND (r.id IS NULL OR r.row_ref = '')"
            ),
            {"f": fid},
        ).scalar()
        assert orphans == 0
    app.dispose()

    lines = c.get(f"/files/{fid}/lines?limit=5", headers=hdr(a)).json()
    assert len(lines) == 5 and lines[0]["row_ref"].startswith("row ")

    # re-import is idempotent
    tasks.run_import(a["tenant_id"], fid, a["user_id"])
    with create_engine(app_url).begin() as conn:
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": a["tenant_id"]})
        assert sums(conn, fid)[0] == exp["rows"]


def test_duplicate_viewer_type_size_and_isolation(env: Any, client: Any) -> None:
    c, deferred = client
    a, b, v = env["ingest_a"], env["ingest_b"], env["viewer"]
    first = upload(c, a, "clean_spend.csv")
    assert first.json()["duplicate"] is True  # already uploaded in test_end_to_end
    n = len(deferred)
    assert upload(c, v, "other.csv", b"a,b\n1,2\n").status_code == 403
    assert upload(c, a, "x.csv", b"%PDF-1.4 not a csv").status_code == 415
    assert upload(c, a, "evil.exe", b"MZ....").status_code == 415
    assert upload(c, a, "empty.csv", b"").status_code == 400
    os.environ["MAX_UPLOAD_BYTES"] = "10"
    from core.config import get_settings

    get_settings.cache_clear()
    assert upload(c, a, "big.csv", b"x" * 50).status_code == 413
    del os.environ["MAX_UPLOAD_BYTES"]
    get_settings.cache_clear()
    assert len(deferred) == n  # rejected uploads enqueue nothing
    # tenant B can't see or touch tenant A's file
    fid = first.json()["id"]
    assert c.get("/files", headers=hdr(b)).json() == []
    assert c.get(f"/files/{fid}", headers=hdr(b)).status_code == 404
    assert c.get(f"/files/{fid}/lines", headers=hdr(b)).status_code == 404
    # same bytes uploaded by tenant B is a separate file in B's tenant
    assert upload(c, b, "clean_spend.csv").json()["duplicate"] is False
