"""Analytics over the spend cube.

Rows come from `v_spend_cube` through the caller's connection, so tenant RLS applies. The
aggregates are computed in an in-memory DuckDB table: DuckDB's postgres scanner would need a
second connection that bypasses the per-request tenant setting, and an extension download at
runtime, so we hand it the already-filtered rows instead.
"""

import csv
import io
import tempfile
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb
from sqlalchemy import Connection, text

UNCLASSIFIED = "UNCLASSIFIED"
TAIL_THRESHOLD = 0.8

COLUMNS = [
    "line_id", "spend_date", "month", "supplier_id", "supplier_name",
    "l1_code", "l1_name", "l2_code", "l2_name", "l3_code", "l3_name",
    "item_key", "quantity", "amount_base", "business_unit",
    "source_file_id", "filename", "raw_line_id", "row_ref",
]  # fmt: skip
UUID_COLS = {"line_id", "supplier_id", "source_file_id", "raw_line_id"}


@dataclass
class Filters:
    date_from: date | None = None
    date_to: date | None = None
    business_unit: str | None = None
    category: str | None = None  # a category code at any level, or UNCLASSIFIED
    supplier_id: str | None = None
    item_key: str | None = None
    month: str | None = None  # YYYY-MM
    file_id: str | None = None

    def where(self) -> tuple[str, dict[str, Any]]:
        parts: list[str] = []
        p: dict[str, Any] = {}
        if self.date_from:
            parts.append("spend_date >= :date_from")
            p["date_from"] = self.date_from
        if self.date_to:
            parts.append("spend_date <= :date_to")
            p["date_to"] = self.date_to
        if self.business_unit:
            parts.append("business_unit = :bu")
            p["bu"] = self.business_unit
        if self.category == UNCLASSIFIED:
            parts.append("category_id IS NULL")
        elif self.category:
            parts.append("(l1_code = :cat OR l2_code = :cat OR l3_code = :cat)")
            p["cat"] = self.category
        if self.supplier_id:
            parts.append("supplier_id::text = :sup")
            p["sup"] = self.supplier_id
        if self.item_key:
            parts.append("item_key = :item")
            p["item"] = self.item_key
        if self.month:
            parts.append("to_char(month, 'YYYY-MM') = :month")
            p["month"] = self.month
        if self.file_id:
            parts.append("source_file_id::text = :file")
            p["file"] = self.file_id
        return (" WHERE " + " AND ".join(parts)) if parts else "", p


def _plain(v: Any) -> Any:
    if isinstance(v, Decimal):
        return round(float(v), 2)
    if isinstance(v, float):
        return round(v, 2)
    if isinstance(v, date):
        return v.isoformat()
    return v


def _rows(rel: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    cols = [d[0] for d in rel.description]
    return [{c: _plain(v) for c, v in zip(cols, r, strict=True)} for r in rel.fetchall()]


def load(conn: Connection, f: Filters) -> duckdb.DuckDBPyConnection:
    """Copy the filtered cube rows into a fresh in-memory DuckDB table named `cube`."""
    where, params = f.where()
    cols = ", ".join(f"{c}::text AS {c}" if c in UUID_COLS else c for c in COLUMNS)
    rows = conn.execute(text(f"SELECT {cols} FROM v_spend_cube{where}"), params).fetchall()
    db = duckdb.connect(":memory:")
    db.execute(
        """
        CREATE TABLE cube (
            line_id VARCHAR, spend_date DATE, month DATE, supplier_id VARCHAR,
            supplier_name VARCHAR, l1_code VARCHAR, l1_name VARCHAR, l2_code VARCHAR,
            l2_name VARCHAR, l3_code VARCHAR, l3_name VARCHAR, item_key VARCHAR,
            quantity DECIMAL(38, 6), amount_base DECIMAL(38, 6), business_unit VARCHAR,
            source_file_id VARCHAR, filename VARCHAR, raw_line_id VARCHAR, row_ref VARCHAR
        )
        """
    )
    if rows:
        # Bulk-load through a CSV file: executemany costs ~0.7 ms a row, COPY is ~100x faster.
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "cube.csv"
            with open(path, "w", newline="") as fh:
                csv.writer(fh).writerows(rows)
            db.execute(f"COPY cube FROM '{path}' (FORMAT csv, NULLSTR '')")
    return db


def summary(db: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    db.execute(
        """
        SELECT coalesce(sum(amount_base), 0) AS total, count(*) AS lines,
               count(DISTINCT supplier_id) AS suppliers,
               count(DISTINCT l3_code) AS categories,
               coalesce(sum(amount_base) FILTER (WHERE l3_code IS NULL), 0) AS unclassified,
               min(spend_date) AS first_date, max(spend_date) AS last_date
        FROM cube
        """
    )
    return _rows(db)[0]


def category_tree(db: duckdb.DuckDBPyConnection) -> list[dict[str, Any]]:
    db.execute(
        f"""
        WITH c AS (
            SELECT *, coalesce(l1_code, '{UNCLASSIFIED}') AS a1,
                   coalesce(l1_name, '(unclassified)') AS n1 FROM cube
        ),
        agg AS (
            SELECT a1 AS code, n1 AS name, 1 AS level, NULL AS parent_code,
                   sum(amount_base) AS amount, count(*) AS lines,
                   count(DISTINCT supplier_id) AS suppliers FROM c GROUP BY a1, n1
            UNION ALL
            SELECT l2_code, l2_name, 2, a1, sum(amount_base), count(*),
                   count(DISTINCT supplier_id) FROM c WHERE l2_code IS NOT NULL
                   GROUP BY l2_code, l2_name, a1
            UNION ALL
            SELECT l3_code, l3_name, 3, l2_code, sum(amount_base), count(*),
                   count(DISTINCT supplier_id) FROM c WHERE l3_code IS NOT NULL
                   GROUP BY l3_code, l3_name, l2_code
        )
        SELECT *, amount / nullif((SELECT sum(amount_base) FROM cube), 0) AS share
        FROM agg ORDER BY level, amount DESC
        """
    )
    return _rows(db)


def top_suppliers(db: duckdb.DuckDBPyConnection, limit: int = 20) -> list[dict[str, Any]]:
    db.execute(
        """
        SELECT supplier_id, supplier_name, sum(amount_base) AS amount, count(*) AS lines,
               count(DISTINCT l3_code) AS categories,
               sum(amount_base) / nullif((SELECT sum(amount_base) FROM cube), 0) AS share
        FROM cube GROUP BY supplier_id, supplier_name ORDER BY amount DESC LIMIT ?
        """,
        [max(1, min(limit, 500))],
    )
    return _rows(db)


def supplier_count(db: duckdb.DuckDBPyConnection, level: int = 3) -> list[dict[str, Any]]:
    code, name = {1: ("l1_code", "l1_name"), 2: ("l2_code", "l2_name")}.get(
        level, ("l3_code", "l3_name")
    )
    db.execute(
        f"""
        WITH per AS (
            SELECT coalesce({code}, '{UNCLASSIFIED}') AS code,
                   coalesce({name}, '(unclassified)') AS name, supplier_id,
                   sum(amount_base) AS amt
            FROM cube GROUP BY 1, 2, 3
        )
        SELECT code, name, count(*) AS suppliers, sum(amt) AS amount,
               max(amt) / nullif(sum(amt), 0) AS top_supplier_share
        FROM per GROUP BY code, name ORDER BY suppliers DESC, amount DESC
        """
    )
    return _rows(db)


def items(db: duckdb.DuckDBPyConnection, limit: int = 50) -> list[dict[str, Any]]:
    """Item keys worth charting: bought in more than one month or from more than one supplier."""
    db.execute(
        """
        SELECT item_key, sum(amount_base) AS amount, count(*) AS lines,
               count(DISTINCT supplier_id) AS suppliers, count(DISTINCT month) AS months
        FROM cube WHERE item_key IS NOT NULL AND quantity > 0
        GROUP BY item_key HAVING count(DISTINCT supplier_id) > 1 OR count(DISTINCT month) > 1
        ORDER BY amount DESC LIMIT ?
        """,
        [max(1, min(limit, 500))],
    )
    return _rows(db)


def price_trend(db: duckdb.DuckDBPyConnection, item_key: str) -> list[dict[str, Any]]:
    """Quantity-weighted unit price in base currency per month and supplier."""
    db.execute(
        """
        SELECT strftime(month, '%Y-%m') AS month, supplier_id, supplier_name,
               sum(amount_base) / sum(quantity) AS unit_price,
               sum(quantity) AS quantity, count(*) AS lines
        FROM cube WHERE item_key = ? AND quantity > 0 AND month IS NOT NULL
        GROUP BY month, supplier_id, supplier_name ORDER BY month, supplier_name
        """,
        [item_key],
    )
    return _rows(db)


def tail_spend(db: duckdb.DuckDBPyConnection, threshold: float = TAIL_THRESHOLD) -> dict[str, Any]:
    """Suppliers ranked by spend; the tail is whoever sits beyond `threshold` cumulative share."""
    db.execute(
        """
        WITH s AS (
            SELECT supplier_id, supplier_name, sum(amount_base) AS amount, count(*) AS lines
            FROM cube GROUP BY supplier_id, supplier_name
        ), r AS (
            SELECT *, sum(amount) OVER (ORDER BY amount DESC, supplier_name
                      ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                      / nullif(sum(amount) OVER (), 0) AS cum_share,
                   sum(amount) OVER (ORDER BY amount DESC, supplier_name
                      ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)
                      / nullif(sum(amount) OVER (), 0) AS prev_share
            FROM s
        )
        SELECT supplier_id, supplier_name, amount, lines, cum_share,
               coalesce(prev_share, 0) >= ? AS is_tail
        FROM r ORDER BY amount DESC, supplier_name
        """,
        [threshold],
    )
    rows = _rows(db)
    tail = [r for r in rows if r["is_tail"]]
    total = sum(r["amount"] for r in rows)
    amount = round(sum(r["amount"] for r in tail), 2)
    return {
        "threshold": threshold,
        "suppliers": len(rows),
        "tail_suppliers": len(tail),
        "tail_amount": amount,
        "tail_share": round(amount / total, 4) if total else 0,
        "rows": rows,
    }


def drill_lines(conn: Connection, f: Filters, limit: int = 100, offset: int = 0) -> dict[str, Any]:
    """The lines behind any dashboard number, straight from Postgres, with their own total."""
    where, params = f.where()
    tot = conn.execute(
        text(
            f"SELECT count(*) AS n, coalesce(sum(amount_base), 0) AS amt FROM v_spend_cube{where}"
        ),
        params,
    ).one()
    rows = conn.execute(
        text(
            "SELECT line_id::text, spend_date, supplier_id::text, supplier_name, "
            "coalesce(l3_name, '(unclassified)') AS category, item_description, quantity, "
            "unit_price, currency, amount, amount_base, business_unit, "
            "source_file_id::text, filename, row_ref FROM v_spend_cube"
            f"{where} ORDER BY spend_date DESC NULLS LAST, filename, row_ref "
            "LIMIT :l OFFSET :o"
        ),
        {**params, "l": max(1, min(limit, 500)), "o": max(0, offset)},
    )
    return {
        "total_lines": tot.n,
        "total_amount": _plain(tot.amt),
        "rows": [{k: _plain(v) for k, v in r._mapping.items()} for r in rows],
    }


def source_of(conn: Connection, line_id: str) -> dict[str, Any] | None:
    r = conn.execute(
        text(
            "SELECT s.id::text AS line_id, f.id::text AS file_id, f.filename, f.kind, "
            "r.row_ref, r.payload_json AS source_row, s.item_description, s.supplier_raw, "
            "s.amount, s.currency, s.amount_base, s.spend_date, s.extract_confidence "
            "FROM spend_line s JOIN raw_line r ON r.id = s.raw_line_id "
            "JOIN source_file f ON f.id = s.source_file_id WHERE s.id::text = :i"
        ),
        {"i": line_id},
    ).first()
    return None if r is None else {k: _plain(v) for k, v in r._mapping.items()}


def _safe(v: Any) -> Any:
    """Neutralise spreadsheet formula injection in exported text cells."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def to_csv(rows: list[dict[str, Any]]) -> str:
    out = io.StringIO()
    if rows:
        w = csv.DictWriter(out, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: _safe(v) for k, v in r.items()})
    return out.getvalue()
