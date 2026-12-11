import csv
import json
import os
import uuid
from collections import Counter
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from core.classify.classifier import classify_lines, norm_desc
from core.classify.taxonomy import ensure_taxonomy, leaf_paths, load_default
from core.config import Settings, get_settings
from core.db.tenant import tenant_conn
from core.llm.client import LLMClient
from core.llm.fake import FakeBackend
from core.llm.types import ChatResult
from tests.helpers import SAMPLES, hdr
from tests.test_suppliers import new_tenant

FIXTURE = [dict(r) for r in csv.DictReader(open(SAMPLES / "classification_labeled.csv"))]
LABEL = {r["description"]: r["l3_code"] for r in FIXTURE}


class OracleBackend(FakeBackend):
    """Answers from the labeled fixture; `conf` overrides per description, `wrong` forces a code."""

    def __init__(self, conf: dict[str, float] | None = None, wrong: dict[str, str] | None = None):
        super().__init__()
        self.conf = conf or {}
        self.wrong = wrong or {}

    def chat(self, model: str, messages: list[dict[str, str]], json_schema: Any) -> ChatResult:
        self.chat_calls.append({"messages": messages})
        items = json.loads(messages[-1]["content"])
        out = [
            {
                "i": it["i"],
                "code": self.wrong.get(it["description"], LABEL.get(it["description"], "99.99.99")),
                "confidence": self.conf.get(it["description"], 0.95),
            }
            for it in items
        ]
        return ChatResult(json.dumps({"items": out}), 1, 1)


def llm_for(b: FakeBackend) -> LLMClient:
    return LLMClient(b, Settings(llm_model_fast="m", llm_model_strong="m", llm_min_interval_s=0))


def add_lines(tenant_id: str, rows: list[dict[str, str]]) -> dict[str, str]:
    """Insert spend lines with descriptions; one supplier row per distinct supplier name."""
    with tenant_conn(tenant_id) as conn:
        fid = conn.execute(
            text(
                "INSERT INTO source_file (tenant_id, filename, mime, kind, sha256, size_bytes, "
                "storage_key, uploaded_by) VALUES (current_setting('app.tenant_id')::uuid, 'f.csv',"
                " 'text/csv', 'csv', :s, 1, 'k', 'u') RETURNING id"
            ),
            {"s": uuid.uuid4().hex},
        ).scalar_one()
        sup: dict[str, str] = {
            r[0]: str(r[1]) for r in conn.execute(text("SELECT display_name, id FROM supplier"))
        }
        for name in sorted({r["supplier"] for r in rows if r.get("supplier")} - set(sup)):
            sup[name] = str(
                conn.execute(
                    text(
                        "INSERT INTO supplier (tenant_id, display_name) VALUES "
                        "(current_setting('app.tenant_id')::uuid, :n) RETURNING id"
                    ),
                    {"n": name},
                ).scalar_one()
            )
        for i, r in enumerate(rows):
            raw = conn.execute(
                text(
                    "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :f, :r, '{}') RETURNING id"
                ),
                {"f": fid, "r": str(i)},
            ).scalar_one()
            conn.execute(
                text(
                    "INSERT INTO spend_line (tenant_id, raw_line_id, source_file_id, supplier_id, "
                    "item_description, amount, currency, amount_base) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :r, :f, :s, :d, 10, 'USD', 10)"
                ),
                {"r": raw, "f": fid, "s": sup.get(r.get("supplier", "")), "d": r["description"]},
            )
    return sup


def cats(tenant_id: str) -> dict[tuple[str, str], tuple[str | None, str | None, float | None]]:
    """(description, supplier) -> (l3 code, source, confidence)."""
    with tenant_conn(tenant_id) as conn:
        rows = conn.execute(
            text(
                "SELECT l.item_description, coalesce(s.display_name, ''), c.code, l.class_source, "
                "l.class_confidence FROM spend_line l LEFT JOIN category c ON c.id = l.category_id "
                "LEFT JOIN supplier s ON s.id = l.supplier_id"
            )
        ).all()
    return {(r[0], r[1]): (r[2], r[3], None if r[4] is None else float(r[4])) for r in rows}


def test_taxonomy_shape() -> None:
    nodes = load_default()
    codes = {n.code for n in nodes}
    assert len(codes) == len(nodes)
    assert {n.level for n in nodes} == {1, 2, 3}
    for n in nodes:
        assert n.level == 1 or n.parent_code in codes
    assert len(leaf_paths()) == 50
    assert set(LABEL.values()) == set(leaf_paths())  # fixture covers every leaf
    assert len(FIXTURE) == 300


def test_norm_desc() -> None:
    assert norm_desc("  Hex bolt, M10 x 50!! ") == "hex bolt m10 x 50"


def test_order_rule_cache_llm_and_zero_calls_on_rerun(env: Any, app_url: str) -> None:
    t = new_tenant(app_url)["tenant_id"]
    rows = [r for r in FIXTURE[:12]]
    sup = add_lines(t, rows)
    # a user rule on the first row's supplier + text beats the model and the cache
    r0 = rows[0]
    with tenant_conn(t) as conn:
        ids = ensure_taxonomy(conn)
        conn.execute(
            text(
                "INSERT INTO classification_rule (tenant_id, supplier_id, description_contains, "
                "category_id, created_by) VALUES (current_setting('app.tenant_id')::uuid, :s, :d, "
                ":c, 'u')"
            ),
            {"s": sup[r0["supplier"]], "d": r0["description"][:8], "c": ids["90.10.10"]},
        )
    b = OracleBackend()
    with tenant_conn(t) as conn:
        st = classify_lines(conn, llm_for(b), Settings(classify_batch=5))
    got = cats(t)
    assert got[(r0["description"], r0["supplier"])][:2] == ("90.10.10", "rule")
    assert st.by_rule >= 1 and st.by_llm == st.groups - st.by_rule and st.by_cache == 0
    assert st.llm_calls == len(b.chat_calls) and st.llm_calls >= 2  # batched by 5
    other = next(r for r in rows[1:] if (r["description"], r["supplier"]) in got)
    assert got[(other["description"], other["supplier"])][:2] == (other["l3_code"], "llm")

    before = len(b.chat_calls)
    with tenant_conn(t) as conn:
        st2 = classify_lines(conn, llm_for(b), Settings(classify_batch=5))
    assert len(b.chat_calls) == before and st2.llm_calls == 0 and st2.lines == 0

    # same description from the same supplier arrives later: served from the cache
    add_lines(t, [{"description": other["description"], "supplier": other["supplier"]}])
    with tenant_conn(t) as conn:
        st3 = classify_lines(conn, llm_for(b))
    assert len(b.chat_calls) == before and st3.by_cache == 1 and st3.llm_calls == 0


def test_batches_of_25(env: Any, app_url: str) -> None:
    t = new_tenant(app_url)["tenant_id"]
    add_lines(t, FIXTURE[:60])
    b = OracleBackend()
    with tenant_conn(t) as conn:
        st = classify_lines(conn, llm_for(b), Settings())
    assert st.llm_calls == 3 and len(b.chat_calls) == 3


def test_low_confidence_review_and_correction_learning(env: Any, app_url: str) -> None:
    from api.main import app

    c = TestClient(app)
    who = new_tenant(app_url)
    t = who["tenant_id"]
    vague, ok = FIXTURE[0], FIXTURE[1]
    add_lines(t, [vague, ok, vague])  # the vague line appears twice
    b = OracleBackend(conf={vague["description"]: 0.4}, wrong={vague["description"]: "90.10.10"})
    with tenant_conn(t) as conn:
        st = classify_lines(conn, llm_for(b), Settings())
    assert st.to_review == 1
    q = c.get("/classification/review", headers=hdr(who)).json()
    assert len(q) == 1 and q[0]["lines"] == 2 and q[0]["category_code"] == "90.10.10"

    bad = c.post(f"/classification/review/{q[0]['id']}/resolve", json={"category_code": "90"},
                 headers=hdr(who))  # fmt: skip
    assert bad.status_code == 422  # only leaf categories
    r = c.post(f"/classification/review/{q[0]['id']}/resolve",
               json={"category_code": vague["l3_code"]}, headers=hdr(who))  # fmt: skip
    assert r.status_code == 200 and r.json()["lines_updated"] == 2
    got = cats(t)[(vague["description"], vague["supplier"])]
    assert got == (vague["l3_code"], "user", 1.0)
    assert c.get("/classification/review", headers=hdr(who)).json() == []

    # the correction is cached (no LLM call for the same text) and shown to the model next time
    add_lines(t, [{"description": vague["description"], "supplier": vague["supplier"]}])
    n = len(b.chat_calls)
    with tenant_conn(t) as conn:
        classify_lines(conn, llm_for(b), Settings())
    assert len(b.chat_calls) == n
    third = FIXTURE[2]
    add_lines(t, [third])
    with tenant_conn(t) as conn:
        classify_lines(conn, llm_for(b), Settings())
    system = b.chat_calls[-1]["messages"][0]["content"]
    assert vague["description"] in system and vague["l3_code"] in system


def test_unknown_code_is_flagged_not_trusted(env: Any, app_url: str) -> None:
    t = new_tenant(app_url)["tenant_id"]
    add_lines(t, [{"description": "totally unknown thing", "supplier": "Apex Trading Co"}])
    with tenant_conn(t) as conn:
        st = classify_lines(conn, llm_for(OracleBackend()), Settings())
        n = conn.execute(text("SELECT count(*) FROM review_item WHERE kind='classification'"))
        assert n.scalar_one() == 1
    assert st.to_review == 1
    assert cats(t)[("totally unknown thing", "Apex Trading Co")] == (None, "llm", 0.0)


def test_rules_api_and_permissions(env: Any, app_url: str) -> None:
    from api.main import app

    c = TestClient(app)
    v = env["viewer"]
    assert c.post("/classification/rules", json={"category_code": "90.10.10",
                  "description_contains": "pens"}, headers=hdr(v)).status_code == 403  # fmt: skip
    who = new_tenant(app_url)
    h = hdr(who)
    assert (
        c.post("/classification/rules", json={"category_code": "90.10.10"}, headers=h).status_code
        == 422
    )
    r = c.post("/classification/rules", json={"category_code": "90.10.10",
               "description_contains": "pens"}, headers=h)  # fmt: skip
    assert r.status_code == 201
    assert c.get("/classification/rules", headers=h).json()[0]["category_code"] == "90.10.10"
    assert c.delete(f"/classification/rules/{r.json()['id']}", headers=h).status_code == 200
    assert c.get("/classification/rules", headers=h).json() == []
    cat = c.get("/categories", headers=h).json()
    assert len(cat) == len(load_default()) and Counter(x["level"] for x in cat)[3] == 50


@pytest.mark.live
@pytest.mark.skipif(not os.environ.get("LLM_MODEL_FAST"), reason="needs LLM_MODEL_FAST")
def test_live_accuracy_report(env: Any, app_url: str) -> None:
    """Run: uv run pytest -m live tests/test_classify.py -s -k accuracy"""
    from core.llm.client import build_default_client

    get_settings.cache_clear()
    t = new_tenant(app_url)["tenant_id"]
    add_lines(t, FIXTURE)
    counted = {"n": 0}
    llm = build_default_client(lambda _r: counted.__setitem__("n", counted["n"] + 1))
    with tenant_conn(t) as conn:
        st = classify_lines(conn, llm, get_settings())
    calls_first = counted["n"]
    got = cats(t)
    l1 = l3 = 0
    wrong: list[tuple[str, str, str | None]] = []
    for r in FIXTURE:
        code = got[(r["description"], r["supplier"])][0]
        l3 += code == r["l3_code"]
        l1 += code is not None and code[:2] == r["l3_code"][:2]
        if code != r["l3_code"]:
            wrong.append((r["description"], r["l3_code"], code))
    n = len(FIXTURE)
    print(f"\nCLASSIFICATION REPORT  lines={n}  llm_calls={st.llm_calls}  to_review={st.to_review}")
    print(f"  level-1 accuracy: {l1 / n:.1%}   level-3 accuracy: {l3 / n:.1%}")
    for d, exp, code in wrong[:25]:
        print(f"  miss: {d!r} expected {exp} got {code}")
    counted["n"] = 0
    with tenant_conn(t) as conn:
        st2 = classify_lines(conn, llm, get_settings())
    assert st2.llm_calls == 0 and counted["n"] == 0  # unchanged data: zero LLM calls
    assert l1 / n >= 0.90 and l3 / n >= 0.75
    assert calls_first >= 1
