import csv
import io
import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import text

from core.classify.taxonomy import ensure_taxonomy, load_default
from core.db.tenant import tenant_conn
from tests.helpers import hdr
from tests.test_suppliers import new_tenant

LEAVES = [n for n in load_default() if n.level == 3]
CAT_A, CAT_B = LEAVES[0], LEAVES[-1]  # different branches of the tree

# supplier, category (None = unclassified), business unit, date, item, qty, amount, file
LINES: list[tuple[str, Any, str, date, str, int, str, str]] = [
    ("Big Co", CAT_A, "Plant 1", date(2025, 1, 10), "bolt", 100, "1000", "a.csv"),
    ("Big Co", CAT_A, "Plant 2", date(2025, 2, 10), "bolt", 100, "1100", "a.csv"),
    ("Mid Co", CAT_A, "Plant 1", date(2025, 2, 12), "bolt", 100, "1200", "a.csv"),
    ("Mid Co", CAT_B, "Plant 1", date(2025, 3, 1), "pallet", 10, "500", "b.csv"),
    ("Small Co", CAT_B, "Plant 2", date(2025, 3, 5), "pallet", 10, "300", "b.csv"),
    ("Tiny One", CAT_B, "Plant 2", date(2025, 3, 6), "tape", 5, "40", "b.csv"),
    ("Tiny Two", None, "Plant 1", date(2025, 3, 7), "misc", 1, "30.55", "b.csv"),
    ("=HYPERLINK(x)", None, "Plant 1", date(2025, 3, 8), "misc", 1, "20", "b.csv"),
]
TOTAL = sum(Decimal(x[6]) for x in LINES)


def seed(tenant_id: str) -> None:
    with tenant_conn(tenant_id) as conn:
        ids = ensure_taxonomy(conn)
        files: dict[str, str] = {}
        sup: dict[str, str] = {}
        for i, (s, cat, bu, d, item, qty, amt, fname) in enumerate(LINES):
            if fname not in files:
                files[fname] = str(
                    conn.execute(
                        text(
                            "INSERT INTO source_file (tenant_id, filename, mime, kind, sha256, "
                            "size_bytes, storage_key, uploaded_by) VALUES "
                            "(current_setting('app.tenant_id')::uuid, :n, 'text/csv', 'csv', :s, 1,"
                            " 'k', 'u') RETURNING id"
                        ),
                        {"n": fname, "s": uuid.uuid4().hex},
                    ).scalar_one()
                )
            if s not in sup:
                sup[s] = str(
                    conn.execute(
                        text(
                            "INSERT INTO supplier (tenant_id, display_name) VALUES "
                            "(current_setting('app.tenant_id')::uuid, :n) RETURNING id"
                        ),
                        {"n": s},
                    ).scalar_one()
                )
            raw = conn.execute(
                text(
                    "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :f, :r, CAST(:p AS jsonb)) "
                    "RETURNING id"
                ),
                {
                    "f": files[fname],
                    "r": f"row {i + 2}",
                    "p": f'{{"Supplier": "{s}"}}'.replace("\\", ""),
                },
            ).scalar_one()
            conn.execute(
                text(
                    "INSERT INTO spend_line (tenant_id, raw_line_id, source_file_id, supplier_raw, "
                    "supplier_id, category_id, item_description, item_key, quantity, "
                    "unit_price, amount, currency, amount_base, spend_date, cost_center) VALUES "
                    "(current_setting('app.tenant_id')::uuid, :r, :f, :s, :sid, :c, :item, :item,"
                    " :q, :up, :a, 'USD', :a, :d, :bu)"
                ),
                {
                    "r": raw, "f": files[fname], "s": s, "sid": sup[s],
                    "c": ids[cat.code] if cat else None, "item": item, "q": qty,
                    "up": Decimal(amt) / qty, "a": Decimal(amt), "d": d, "bu": bu,
                },
            )  # fmt: skip


def setup(app_url: str) -> tuple[TestClient, dict[str, str]]:
    from api.main import app

    who = new_tenant(app_url)
    seed(who["tenant_id"])
    return TestClient(app), who


def get(c: TestClient, who: dict[str, str], path: str, **params: Any) -> Any:
    r = c.get(f"/analytics/{path}", params=params, headers=hdr(who))
    assert r.status_code == 200, r.text
    return r.json()


def test_totals_reconcile_across_every_view(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    with tenant_conn(who["tenant_id"]) as conn:
        db_total = conn.execute(text("SELECT sum(amount_base) FROM spend_line")).scalar_one()
    assert db_total == TOTAL
    close = lambda a: abs(a - float(TOTAL)) < 0.01  # noqa: E731
    s = get(c, who, "summary")
    assert close(s["total"]) and s["lines"] == len(LINES)
    tree = get(c, who, "category-tree")
    assert close(sum(r["amount"] for r in tree if r["level"] == 1))
    assert close(sum(r["amount"] for r in get(c, who, "top-suppliers", limit=500)))
    assert close(sum(r["amount"] for r in get(c, who, "tail-spend")["rows"]))
    assert close(sum(r["amount"] for r in get(c, who, "supplier-count")))
    d = get(c, who, "lines")
    assert d["total_lines"] == len(LINES) and close(d["total_amount"])
    assert close(sum(r["amount_base"] for r in d["rows"]))
    assert s["unclassified"] == 50.55


def test_category_tree_rolls_up(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    tree = get(c, who, "category-tree")
    by = {r["code"]: r for r in tree}
    assert by[CAT_A.code]["amount"] == 3300 and by[CAT_B.code]["amount"] == 840
    assert by["UNCLASSIFIED"]["amount"] == 50.55
    for lvl in (1, 2):
        for r in tree:
            if r["level"] == lvl:
                kids = [k for k in tree if k["level"] == lvl + 1 and k["parent_code"] == r["code"]]
                if kids:
                    assert abs(sum(k["amount"] for k in kids) - r["amount"]) < 0.01


def test_filters(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    assert get(c, who, "summary", business_unit="Plant 2")["total"] == 1100 + 300 + 40
    assert get(c, who, "summary", date_from="2025-03-01", date_to="2025-03-05")["total"] == 800
    assert get(c, who, "summary", category=CAT_B.code)["total"] == 840
    assert get(c, who, "summary", category=CAT_B.parent_code)["total"] >= 840  # any level
    assert get(c, who, "summary", category="UNCLASSIFIED")["total"] == 50.55
    both = get(c, who, "summary", business_unit="Plant 1", category=CAT_A.code)
    assert both["total"] == 2200
    opts = get(c, who, "filters")
    assert opts["business_units"] == ["Plant 1", "Plant 2"] and opts["categories"]


def test_top_suppliers_and_supplier_count(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    top = get(c, who, "top-suppliers", limit=2)
    got = [(t["supplier_name"], t["amount"]) for t in top]
    assert got == [("Big Co", 2100), ("Mid Co", 1700)]
    counts = {r["code"]: r["suppliers"] for r in get(c, who, "supplier-count")}
    assert counts[CAT_A.code] == 2 and counts[CAT_B.code] == 3  # Mid, Small, Tiny One
    assert counts["UNCLASSIFIED"] == 2


def test_price_trend_is_quantity_weighted_per_month(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    assert {i["item_key"] for i in get(c, who, "items")} >= {"bolt"}
    rows = get(c, who, "price-trend", item_key="bolt")
    assert [(r["month"], r["supplier_name"], r["unit_price"]) for r in rows] == [
        ("2025-01", "Big Co", 10.0),
        ("2025-02", "Big Co", 11.0),
        ("2025-02", "Mid Co", 12.0),
    ]


def test_tail_spend_matches_brute_force(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    t = get(c, who, "tail-spend", threshold=0.8)
    per: dict[str, Decimal] = {}
    for s, _c, _b, _d, _i, _q, a, _f in LINES:
        per[s] = per.get(s, Decimal(0)) + Decimal(a)
    cum, tail = Decimal(0), set()
    for s, a in sorted(per.items(), key=lambda kv: -kv[1]):
        if cum / TOTAL >= Decimal("0.8"):
            tail.add(s)
        cum += a
    assert {r["supplier_name"] for r in t["rows"] if r["is_tail"]} == tail
    assert t["tail_suppliers"] == len(tail) and 0 < t["tail_share"] < 0.2
    assert c.get("/analytics/tail-spend?threshold=1.5", headers=hdr(who)).status_code == 422


def test_drill_down_two_hops_to_the_source_row(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    top = get(c, who, "top-suppliers")[0]
    # hop 1: the lines behind the number, which add up to the number
    d = get(c, who, "lines", supplier_id=top["supplier_id"])
    assert abs(d["total_amount"] - top["amount"]) < 0.01 and d["total_lines"] == top["lines"]
    assert get(c, who, "lines", month="2025-02", item_key="bolt")["total_lines"] == 2
    # hop 2: the line's original file and row
    src = get(c, who, f"lines/{d['rows'][0]['line_id']}/source")
    assert src["filename"] == "a.csv" and src["row_ref"].startswith("row ")
    assert src["source_row"]["Supplier"] == "Big Co" or src["source_row"]["Supplier"] == "Mid Co"
    assert c.get(f"/analytics/lines/{uuid.uuid4()}/source", headers=hdr(who)).status_code == 404


def test_csv_export(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    r = c.get("/analytics/export/top-suppliers", headers=hdr(who))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows) == 6 and rows[0]["supplier_name"] == "Big Co"
    assert any(x["supplier_name"] == "'=HYPERLINK(x)" for x in rows)  # no formula injection
    lines = list(
        csv.DictReader(io.StringIO(c.get("/analytics/export/lines", headers=hdr(who)).text))
    )
    assert len(lines) == len(LINES)
    filt = c.get("/analytics/export/category-tree?business_unit=Plant 2", headers=hdr(who))
    assert filt.status_code == 200 and "Plant" not in filt.text
    assert c.get("/analytics/export/nope", headers=hdr(who)).status_code == 404
    assert c.get("/analytics/export/price-trend", headers=hdr(who)).status_code == 422
    assert c.get("/analytics/export/price-trend?item_key=bolt", headers=hdr(who)).status_code == 200


def test_tenant_isolation_and_auth(env: Any, app_url: str) -> None:
    c, who = setup(app_url)
    other = new_tenant(app_url)
    assert get(c, other, "summary")["total"] == 0 and get(c, other, "lines")["rows"] == []
    assert get(c, other, "category-tree") == [] or all(
        r["amount"] == 0 for r in get(c, other, "category-tree")
    )
    line = get(c, who, "lines")["rows"][0]["line_id"]
    assert c.get(f"/analytics/lines/{line}/source", headers=hdr(other)).status_code == 404
    assert c.get("/analytics/summary").status_code == 401
