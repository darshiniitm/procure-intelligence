"""Run family A against the real API and store results for rating.

    python -m evals.run --email you@example.com --label baseline
    python -m evals.run --tenant <uuid> --label baseline --case A-014 --case A-015

Each data shape lives in its own sandbox tenant (re-seeded on every run), so the system under
test sees exactly the planted lines. Results are stored in the rater's tenant.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import text

from core.classify.taxonomy import ensure_taxonomy
from core.config import get_settings
from core.db.session import get_engine
from core.db.tenant import tenant_conn
from evals.datasets import Line, build
from evals.diff import compare
from evals.resolve import VIEW_NAME

GOLDEN = Path(__file__).parent / "golden"


def sandbox(shape: str) -> tuple[str, str]:
    """(tenant_id, user_id) of the sandbox for one data shape, created on first use."""
    uid, email = f"eval-sbx-{shape}", f"eval-sbx-{shape}@eval.invalid"
    with get_engine().begin() as c:
        c.execute(
            text('INSERT INTO "user" (id, name, email) VALUES (:i, :n, :e) ON CONFLICT DO NOTHING'),
            {"i": uid, "n": f"eval {shape}", "e": email},
        )
        row = c.execute(text("SELECT tenant_id FROM my_membership(:i)"), {"i": uid}).first()
        if row is None:
            row = c.execute(
                text("SELECT tenant_id FROM claim_signup(:i, :e, :n)"),
                {"i": uid, "e": email, "n": f"eval {shape}"},
            ).one()
    return str(row[0]), uid


def seed(tenant_id: str, lines: list[Line]) -> dict[str, dict[str, str]]:
    """Replace the sandbox's data with the planted lines. Returns name -> id maps."""
    ids: dict[str, dict[str, str]] = {"supplier": {}, "file": {}}
    with tenant_conn(tenant_id) as c:
        for t in ("spend_line", "raw_line", "source_file", "supplier"):
            c.execute(text(f"DELETE FROM {t}"))
        cat = ensure_taxonomy(c)
        for x in lines:
            if x.file not in ids["file"]:
                ids["file"][x.file] = str(
                    c.execute(
                        text(
                            "INSERT INTO source_file (tenant_id, filename, mime, kind, sha256, "
                            "size_bytes, storage_key, uploaded_by) VALUES "
                            "(current_setting('app.tenant_id')::uuid, :n, 'text/csv', 'csv', :s, "
                            "1, 'k', 'eval') RETURNING id"
                        ),
                        {"n": x.file, "s": hashlib.sha256(x.file.encode()).hexdigest()},
                    ).scalar_one()
                )
            if x.supplier not in ids["supplier"]:
                ids["supplier"][x.supplier] = str(
                    c.execute(
                        text(
                            "INSERT INTO supplier (tenant_id, display_name) VALUES "
                            "(current_setting('app.tenant_id')::uuid, :n) RETURNING id"
                        ),
                        {"n": x.supplier},
                    ).scalar_one()
                )
            payload = {
                "Supplier": x.supplier,
                "Item": x.item,
                "Amount": str(x.amount),
                "Currency": x.currency,
                "Date": x.day.isoformat() if x.day else "",
            }
            raw = c.execute(
                text(
                    "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) "
                    "VALUES (current_setting('app.tenant_id')::uuid, :f, :r, CAST(:p AS jsonb)) "
                    "RETURNING id"
                ),
                {"f": ids["file"][x.file], "r": x.row_ref, "p": json.dumps(payload)},
            ).scalar_one()
            c.execute(
                text(
                    "INSERT INTO spend_line (tenant_id, raw_line_id, source_file_id, supplier_raw, "
                    "supplier_id, category_id, item_description, item_key, quantity, unit_price, "
                    "amount, currency, amount_base, spend_date, cost_center) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :r, :f, :s, :sid, :c, :it, :it, :q, "
                    ":up, :a, :cur, :ab, :d, :bu)"
                ),
                {
                    "r": raw, "f": ids["file"][x.file], "s": x.supplier,
                    "sid": ids["supplier"][x.supplier], "c": cat[x.cat] if x.cat else None,
                    "it": x.item, "q": x.qty, "up": x.unit_price, "a": x.amount,
                    "cur": x.currency, "ab": x.amount_base, "d": x.day, "bu": x.bu,
                },
            )  # fmt: skip
    return ids


def call(
    client: TestClient, hdr: dict[str, str], req: dict[str, Any], ids: dict[str, dict[str, str]]
) -> dict[str, Any]:
    q, f, a, t = req["question"], dict(req["filters"]), req["args"], req["target"]
    base = "/analytics/"
    if q == "summary":
        path, params = "summary", f
    elif q == "tree":
        path, params = "category-tree", f
    elif q == "top":
        path, params = "top-suppliers", {**f, **({"limit": a["limit"]} if a["limit"] else {})}
    elif q == "count":
        path, params = "supplier-count", {**f, "level": a["level"]}
    elif q == "trend":
        path, params = "price-trend", {**f, "item_key": a["item_key"]}
    elif q == "tail":
        path, params = "tail-spend", {**f, "threshold": a["threshold"]}
    elif q == "drill":
        params = {**f, "limit": 500}
        if "supplier" in t:
            params["supplier_id"] = ids["supplier"].get(t["supplier"], "00000000-0000-0000-0000-0")
        if "month" in t:
            params["month"] = t["month"]
        if "item" in t:
            params["item_key"] = t["item"]
        if "file" in t:
            params["file_id"] = ids["file"].get(t["file"], "00000000-0000-0000-0000-0")
        r = client.get(base + "lines", params=params, headers=hdr)
        out: dict[str, Any] = {"status": r.status_code, "body": None}
        if r.status_code != 200:
            out["body"] = r.text
            return out
        lines = r.json()
        src = None
        if lines["rows"]:
            sr = client.get(f"{base}lines/{lines['rows'][0]['line_id']}/source", headers=hdr)
            src = {
                "status": sr.status_code,
                "body": sr.json() if sr.status_code == 200 else sr.text,
            }
        out["body"] = {"lines": lines, "source": src}
        return out
    else:
        view = req["export_view"]
        extra = {k: a[k] for k in ("item_key", "level") if k in a}
        r = client.get(base + f"export/{VIEW_NAME[view]}", params={**f, **extra}, headers=hdr)
        return {"status": r.status_code, "body": r.text}
    r = client.get(base + path, params=params, headers=hdr)
    return {"status": r.status_code, "body": r.json() if r.status_code == 200 else r.text}


def git_sha() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        return os.environ.get("GIT_SHA", "unknown")


def rater_tenant(email: str | None, tenant: str | None) -> str:
    if tenant:
        return tenant
    with get_engine().begin() as c:
        uid = c.execute(text('SELECT id FROM "user" WHERE email = :e'), {"e": email}).scalar()
        row = c.execute(text("SELECT tenant_id FROM my_membership(:i)"), {"i": uid}).first()
    if row is None:
        raise SystemExit(f"no account found for {email}")
    return str(row[0])


def run(rater: str, label: str, only: list[str]) -> str:
    from api.main import app

    secret = get_settings().auth_jwt_secret
    if not secret:
        raise SystemExit("AUTH_JWT_SECRET is not set")
    items = [json.loads(p.read_text()) for p in sorted((GOLDEN / "A").glob("A-*.json"))]
    items = [i for i in items if not only or i["id"] in only]
    client = TestClient(app)
    with tenant_conn(rater) as c:
        run_id = str(
            c.execute(
                text(
                    "INSERT INTO eval_run (tenant_id, family, label, meta_json) VALUES "
                    "(current_setting('app.tenant_id')::uuid, 'A', :l, CAST(:m AS jsonb)) "
                    "RETURNING id"
                ),
                {"l": label, "m": json.dumps({"git_sha": git_sha(), "cases": len(items)})},
            ).scalar_one()
        )
    ready: dict[str, tuple[dict[str, str], dict[str, dict[str, str]]]] = {}
    passed = 0
    for it in items:
        shape = it["request"]["shape"]
        if shape not in ready:
            tid, uid = sandbox(shape)
            ids = seed(tid, build(shape))
            tok = jwt.encode(
                {"sub": uid, "tenant_id": tid, "exp": 4102444800}, secret, algorithm="HS256"
            )
            ready[shape] = ({"Authorization": f"Bearer {tok}"}, ids)
        hdr, ids = ready[shape]
        err = None
        try:
            actual = call(client, hdr, it["request"], ids)
            diff = compare(it["request"]["question"], it["golden"], actual)
        except Exception as e:  # keep going: a crash is a result too
            actual, diff, err = None, [], f"{type(e).__name__}: {e}"
        ok = err is None and not diff
        passed += ok
        with tenant_conn(rater) as c:
            c.execute(
                text(
                    "INSERT INTO eval_result (tenant_id, run_id, case_id, family, coordinates, "
                    "request_json, golden_json, actual_json, auto_diff, auto_pass, error) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :r, :c, 'A', CAST(:co AS jsonb), "
                    "CAST(:rq AS jsonb), CAST(:g AS jsonb), CAST(:a AS jsonb), CAST(:d AS jsonb), "
                    ":p, :e)"
                ),
                {
                    "r": run_id, "c": it["id"], "co": json.dumps(it["coordinates"]),
                    "rq": json.dumps(it["request"]), "g": json.dumps(it["golden"]),
                    "a": json.dumps(actual), "d": json.dumps(diff), "p": ok, "e": err,
                },
            )  # fmt: skip
        print(f"{it['id']} {'ok  ' if ok else 'DIFF'} {len(diff)} {err or ''}")
    print(f"run {run_id}: {passed}/{len(items)} match the golden automatically")
    return run_id


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email")
    ap.add_argument("--tenant")
    ap.add_argument("--label", default="run")
    ap.add_argument("--case", action="append", default=[])
    a = ap.parse_args()
    if not (a.email or a.tenant):
        sys.exit("give --email or --tenant (the account that will rate the results)")
    run(rater_tenant(a.email, a.tenant), a.label, a.case)


if __name__ == "__main__":
    main()
