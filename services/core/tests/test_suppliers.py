import itertools
import json
import os
import re
import uuid
import zlib
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from core.config import Settings, get_settings
from core.db.tenant import tenant_conn
from core.llm.client import LLMClient
from core.llm.fake import FakeBackend
from core.llm.types import ChatResult
from core.suppliers.clean import clean_name
from core.suppliers.normalize import normalize_suppliers
from tests.helpers import hdr
from tests.supplier_fixture import GROUPS

LABEL = {clean_name(v): g for g, vs in GROUPS.items() for v in vs}


class NgramBackend(FakeBackend):
    """Char-trigram hashing embedder (deterministic, no network) and a chat stub that answers
    from the labels, standing in for the grey-zone LLM."""

    def __init__(self, verdict: str | None = None) -> None:
        super().__init__()
        self.verdict = verdict
        self.judged: list[tuple[str, str]] = []

    def embed(self, model: str, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * 768
            s = f"  {t}  "
            for i in range(len(s) - 2):
                v[zlib.crc32(s[i : i + 3].encode()) % 768] += 1.0
            n = sum(x * x for x in v) ** 0.5 or 1.0
            out.append([x / n for x in v])
        return out

    def chat(self, model: str, messages: list[dict[str, str]], json_schema: Any) -> ChatResult:
        m = re.search(r"Name A: (.*)\nName B: (.*)", messages[-1]["content"])
        assert m
        a, b = m.group(1), m.group(2)
        self.judged.append((a, b))
        v = self.verdict or ("same" if LABEL.get(a) == LABEL.get(b) else "different")
        return ChatResult(json.dumps({"verdict": v, "reason": "test"}), 1, 1)


def llm_for(backend: NgramBackend) -> LLMClient:
    s = Settings(llm_model_fast="m", llm_model_strong="m", embed_model="e", llm_min_interval_s=0)
    return LLMClient(backend, s)


def new_tenant(app_url: str) -> dict[str, str]:
    tag = uuid.uuid4().hex[:8]
    with create_engine(app_url).begin() as c:
        c.execute(
            text('INSERT INTO "user" (id, name, email) VALUES (:i, :n, :e)'),
            {"i": f"u-{tag}", "n": tag, "e": f"{tag}@example.com"},
        )
        tid, role = c.execute(
            text("SELECT * FROM claim_signup(:i, :e, :n)"),
            {"i": f"u-{tag}", "e": f"{tag}@example.com", "n": tag},
        ).one()
    return {"user_id": f"u-{tag}", "tenant_id": str(tid), "role": role}


def add_lines(tenant_id: str, names: list[str]) -> None:
    with tenant_conn(tenant_id) as conn:
        fid = conn.execute(
            text(
                "INSERT INTO source_file (tenant_id, filename, mime, kind, sha256, size_bytes, "
                "storage_key, uploaded_by) VALUES (current_setting('app.tenant_id')::uuid, 'f.csv',"
                " 'text/csv', 'csv', :s, 1, 'k', 'u') RETURNING id"
            ),
            {"s": uuid.uuid4().hex},
        ).scalar_one()
        for i, name in enumerate(names):
            raw = conn.execute(
                text(
                    "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :f, :r, '{}') RETURNING id"
                ),
                {"f": fid, "r": str(i)},
            ).scalar_one()
            conn.execute(
                text(
                    "INSERT INTO spend_line (tenant_id, raw_line_id, source_file_id, supplier_raw, "
                    "amount, currency, amount_base) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :r, :f, :n, 10, 'USD', 10)"
                ),
                {"r": raw, "f": fid, "n": name},
            )


def assignment(tenant_id: str) -> dict[str, str]:
    with tenant_conn(tenant_id) as conn:
        rows = conn.execute(text("SELECT DISTINCT supplier_raw, supplier_id FROM spend_line")).all()
    return {r[0]: str(r[1]) for r in rows}


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("ACME Industrial Supplies Ltd.", "acme industrial supplies"),
        ("Initech Pvt. Ltd", "initech"),
        ("The Globex Corporation", "globex"),
        ("Smith & Sons, LLC", "smith and sons"),
        ("  Müller   GmbH ", "muller"),
        ("Ltd", "ltd"),
        ("Stark Industries, L.L.C.", "stark industries"),
    ],
)
def test_clean_name(raw: str, clean: str) -> None:
    assert clean_name(raw) == clean


def test_acceptance_labeled_variants(env: Any, app_url: str) -> None:
    t = new_tenant(app_url)["tenant_id"]
    names = [n for vs in GROUPS.values() for n in vs]
    add_lines(t, names)
    backend = NgramBackend()
    with tenant_conn(t) as conn:
        # trigram stub vectors are weaker than a real embedding model, so widen the grey zone
        st = normalize_suppliers(conn, llm_for(backend), Settings(supplier_grey_low=0.4))
    got = assignment(t)
    assert len(got) == len(names)

    dup_pairs = [(a, b) for vs in GROUPS.values() for a, b in itertools.combinations(vs, 2)]
    merged = sum(got[a] == got[b] for a, b in dup_pairs)
    recall = merged / len(dup_pairs)
    distinct_merged = [
        (a, b)
        for (ga, va), (gb, vb) in itertools.combinations(GROUPS.items(), 2)
        for a in va
        for b in vb
        if got[a] == got[b]
    ]
    print(f"recall={recall:.3f} merged={merged}/{len(dup_pairs)} stats={st}")
    assert distinct_merged == []
    assert recall >= 0.95


def test_user_decisions_win(env: Any, app_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    from api.main import app

    c = TestClient(app)
    who = new_tenant(app_url)
    t = who["tenant_id"]
    add_lines(t, ["Acme Industrial Supplies Ltd", "Acme Industrial Suplies", "Acme Logistics Inc"])
    with tenant_conn(t) as conn:
        normalize_suppliers(conn, llm_for(NgramBackend()), get_settings())
    sups = c.get("/suppliers", headers=hdr(who)).json()
    assert len(sups) == 2
    big = next(s for s in sups if s["aliases"] == 2)
    small = next(s for s in sups if s["aliases"] == 1)

    # split the typo alias out; it must stay out when the same raw name shows up again
    detail = c.get(f"/suppliers/{big['id']}", headers=hdr(who)).json()
    typo = next(a for a in detail["aliases"] if a["alias_clean"] == "acme industrial suplies")
    r = c.post(f"/suppliers/{big['id']}/split", json={"alias_ids": [typo["id"]]}, headers=hdr(who))
    assert r.status_code == 200, r.text
    new_id = r.json()["new_supplier_id"]
    add_lines(t, ["ACME INDUSTRIAL SUPLIES"])
    with tenant_conn(t) as conn:
        normalize_suppliers(conn, llm_for(NgramBackend("same")), get_settings())
    assert assignment(t)["ACME INDUSTRIAL SUPLIES"] == new_id
    aliases = c.get(f"/suppliers/{new_id}", headers=hdr(who)).json()["aliases"]
    assert {a["source"] for a in aliases} == {"user"} | {
        a["source"] for a in aliases if a["source"] != "user"
    }
    assert next(a for a in aliases if a["id"] == typo["id"])["source"] == "user"

    # cannot move every alias off a supplier
    assert (
        c.post(
            f"/suppliers/{small['id']}/split",
            json={
                "alias_ids": [
                    a["id"]
                    for a in c.get(f"/suppliers/{small['id']}", headers=hdr(who)).json()["aliases"]
                ]
            },
            headers=hdr(who),
        ).status_code
        == 422
    )

    # merge, then rename
    r = c.post(
        "/suppliers/merge", json={"target_id": big["id"], "source_ids": [new_id]}, headers=hdr(who)
    )
    assert r.status_code == 200 and r.json()["merged"] == 1
    assert assignment(t)["ACME INDUSTRIAL SUPLIES"] == big["id"]
    assert (
        c.patch(
            f"/suppliers/{big['id']}", json={"display_name": "Acme Industrial"}, headers=hdr(who)
        ).status_code
        == 200
    )
    names = {s["display_name"] for s in c.get("/suppliers", headers=hdr(who)).json()}
    assert "Acme Industrial" in names


def test_unsure_goes_to_review(env: Any, app_url: str) -> None:
    from api.main import app

    c = TestClient(app)
    who = new_tenant(app_url)
    t = who["tenant_id"]
    add_lines(t, ["Acme Industrial Supplies", "Acme Industrial Suplies Group"])
    backend = NgramBackend("unsure")
    s = Settings(supplier_merge_threshold=0.999, supplier_grey_low=0.5)
    with tenant_conn(t) as conn:
        st = normalize_suppliers(conn, llm_for(backend), s)
    assert st.to_review == 1 and len(backend.judged) == 1
    q = c.get("/suppliers/review", headers=hdr(who)).json()
    assert len(q) == 1 and q[0]["pair"]["reason"]
    r = c.post(
        f"/suppliers/review/{q[0]['id']}/resolve", json={"action": "merge"}, headers=hdr(who)
    )
    assert r.status_code == 200
    assert len(set(assignment(t).values())) == 1
    assert c.get("/suppliers/review", headers=hdr(who)).json() == []


def test_without_llm_only_exact_matching(env: Any, app_url: str) -> None:
    t = new_tenant(app_url)["tenant_id"]
    add_lines(t, ["Initech Pvt Ltd", "INITECH PRIVATE LIMITED", "Initec Pvt Ltd"])
    with tenant_conn(t) as conn:
        st = normalize_suppliers(conn, None, get_settings())
    got = assignment(t)
    assert not st.embedded
    assert got["Initech Pvt Ltd"] == got["INITECH PRIVATE LIMITED"] != got["Initec Pvt Ltd"]


def test_viewer_cannot_change_and_tenants_isolated(env: Any, app_url: str) -> None:
    from api.main import app

    c = TestClient(app)
    a, b = env["ingest_a"], env["viewer"]
    r = c.post(
        "/suppliers/merge",
        json={"target_id": str(uuid.uuid4()), "source_ids": [str(uuid.uuid4())]},
        headers=hdr(b),
    )
    assert r.status_code == 403
    other = new_tenant(app_url)
    add_lines(other["tenant_id"], ["Only Mine Ltd"])
    with tenant_conn(other["tenant_id"]) as conn:
        normalize_suppliers(conn, None, get_settings())
    assert all(
        s["display_name"] != "Only Mine Ltd" for s in c.get("/suppliers", headers=hdr(a)).json()
    )


@pytest.mark.live
@pytest.mark.skipif(
    not (os.environ.get("EMBED_MODEL") and os.environ.get("LLM_MODEL_FAST")),
    reason="needs EMBED_MODEL and LLM_MODEL_FAST",
)
def test_live_acceptance(env: Any, app_url: str) -> None:
    from core.llm.client import build_default_client

    get_settings.cache_clear()
    t = new_tenant(app_url)["tenant_id"]
    names = [n for vs in GROUPS.values() for n in vs]
    add_lines(t, names)
    with tenant_conn(t) as conn:
        st = normalize_suppliers(conn, build_default_client(), get_settings())
    got = assignment(t)
    dup = [(a, b) for vs in GROUPS.values() for a, b in itertools.combinations(vs, 2)]
    recall = sum(got[a] == got[b] for a, b in dup) / len(dup)
    bad = [
        (a, b)
        for (_, va), (_, vb) in itertools.combinations(GROUPS.items(), 2)
        for a in va
        for b in vb
        if got[a] == got[b]
    ]
    print(f"LIVE recall={recall:.3f} bad={bad} stats={st}")
    assert bad == [] and recall >= 0.95
