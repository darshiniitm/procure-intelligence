"""Ingestion workflows. Each function runs inside a tenant-scoped connection (RLS)."""

import json
import logging
from decimal import Decimal
from typing import Any, Literal, cast
from uuid import UUID

from sqlalchemy import Connection, text

from core.audit.log import record
from core.config import get_settings
from core.ingest.pdf import LOW_CONFIDENCE, PdfExtractor, extract_lines
from core.ingest.tabular import (
    CANONICAL,
    Mapping,
    MappingProposal,
    missing_required,
    parse_date,
    parse_rows,
    read_rows,
    rule_mapping,
    validate_mapping,
)
from core.llm.client import LLMClient
from core.llm.prompt_loader import load_prompt
from core.llm.types import LLMError
from core.storage.base import StorageBackend

log = logging.getLogger(__name__)
Kind = Literal["csv", "xlsx"]


def set_status(conn: Connection, file_id: str, status: str) -> None:
    conn.execute(
        text("UPDATE source_file SET status = :s WHERE id = :i"), {"s": status, "i": file_id}
    )


def start_job(conn: Connection, file_id: str, kind: str) -> str:
    return str(
        conn.execute(
            text(
                "INSERT INTO ingest_job (tenant_id, source_file_id, kind, status) VALUES "
                "(current_setting('app.tenant_id')::uuid, :f, :k, 'running') RETURNING id"
            ),
            {"f": file_id, "k": kind},
        ).scalar_one()
    )


def finish_job(
    conn: Connection, job_id: str, ok: bool, stats: dict[str, Any], error: str | None = None
) -> None:
    conn.execute(
        text(
            "UPDATE ingest_job SET status = :s, error = :e, stats_json = CAST(:j AS jsonb), "
            "updated_at = now() WHERE id = :i"
        ),
        {"s": "succeeded" if ok else "failed", "e": error, "j": json.dumps(stats), "i": job_id},
    )


def fx_factor(conn: Connection, currency: str, base: str) -> Decimal:
    """Multiply an amount in `currency` by this to get the base currency."""
    rates = {
        r[0]: Decimal(r[1])
        for r in conn.execute(
            text("SELECT currency, usd_per_unit FROM fx_rate WHERE currency IN (:a, :b)"),
            {"a": currency, "b": base},
        )
    }
    if currency not in rates or base not in rates:
        raise ValueError(f"no exchange rate for {currency}->{base}")
    return rates[currency] / rates[base]


def propose_mapping(rows: list[list[Any]], llm: LLMClient | None) -> tuple[Mapping, str]:
    """Rules first; ask the LLM only to fill required gaps. Returns (mapping, proposed_by)."""
    m = rule_mapping(rows)
    if not missing_required(m) or llm is None:
        return m, "rules"
    prompt, version = load_prompt("column_mapping")
    sample = rows[m.header_row : m.header_row + 31]
    try:
        p = llm.complete(
            "column_mapping",
            [
                {"role": "system", "content": prompt.replace("{fields}", ", ".join(CANONICAL))},
                {"role": "user", "content": json.dumps(sample, default=str)},
            ],
            MappingProposal,
            version,
        )
    except LLMError:
        log.warning("LLM mapping failed; keeping rule-based proposal")
        return m, "rules"
    headers = [str(c).strip() if c is not None else "" for c in rows[m.header_row]]
    for k, col in p.fields.items():
        if k in CANONICAL and col in headers and not m.fields.get(k):
            m.fields[k] = col
    m.default_currency = m.default_currency or p.default_currency
    m.date_dayfirst = p.date_dayfirst
    return m, "llm"


def analyze_tabular(
    conn: Connection, storage: StorageBackend, file_id: str, llm: LLMClient | None
) -> dict[str, Any]:
    f = conn.execute(
        text("SELECT kind, storage_key FROM source_file WHERE id = :i"), {"i": file_id}
    ).one()
    with storage.open(f.storage_key) as fh:
        rows = read_rows(fh, cast(Kind, f.kind))
    if not rows:
        raise ValueError("file is empty")
    m, by = propose_mapping(rows, llm)
    conn.execute(
        text(
            "INSERT INTO column_mapping (source_file_id, tenant_id, mapping_json, proposed_by) "
            "VALUES (:f, current_setting('app.tenant_id')::uuid, CAST(:m AS jsonb), :b) "
            "ON CONFLICT (source_file_id) DO UPDATE SET mapping_json = EXCLUDED.mapping_json, "
            "proposed_by = EXCLUDED.proposed_by, confirmed_by = NULL, confirmed_at = NULL"
        ),
        {"f": file_id, "m": m.model_dump_json(), "b": by},
    )
    return {
        "rows": len(rows),
        "header_row": m.header_row,
        "proposed_by": by,
        "missing": missing_required(m),
    }


def import_tabular(
    conn: Connection, storage: StorageBackend, file_id: str, user_id: str
) -> dict[str, Any]:
    f = conn.execute(
        text("SELECT kind, storage_key FROM source_file WHERE id = :i"), {"i": file_id}
    ).one()
    mrow = conn.execute(
        text("SELECT mapping_json, confirmed_at FROM column_mapping WHERE source_file_id = :i"),
        {"i": file_id},
    ).one_or_none()
    if mrow is None or mrow.confirmed_at is None:
        raise ValueError("mapping has not been confirmed")
    m = Mapping.model_validate(mrow.mapping_json)
    with storage.open(f.storage_key) as fh:
        rows = read_rows(fh, cast(Kind, f.kind))
    problems = validate_mapping(
        m, [str(c).strip() if c is not None else "" for c in rows[m.header_row]]
    )
    if problems:
        raise ValueError("; ".join(problems))

    base = get_settings().base_currency
    res = parse_rows(rows, m, base)
    # Re-import is idempotent: replace what this file produced before.
    conn.execute(text("DELETE FROM spend_line WHERE source_file_id = :i"), {"i": file_id})
    conn.execute(text("DELETE FROM raw_line WHERE source_file_id = :i"), {"i": file_id})

    factors: dict[str, Decimal] = {}
    totals: dict[str, Decimal] = {}
    base_total = Decimal(0)
    for ln in res.lines:
        if ln.currency not in factors:
            factors[ln.currency] = fx_factor(conn, ln.currency, base)
        amount_base = (ln.amount * factors[ln.currency]).quantize(Decimal("0.0001"))
        raw_id = conn.execute(
            text(
                "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) VALUES "
                "(current_setting('app.tenant_id')::uuid, :f, :r, CAST(:p AS jsonb)) RETURNING id"
            ),
            {"f": file_id, "r": ln.row_ref, "p": json.dumps(ln.payload)},
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO spend_line (tenant_id, raw_line_id, source_file_id, supplier_raw, "
                "item_description, quantity, unit, unit_price, amount, currency, amount_base, "
                "spend_date, gl_code, cost_center, po_number, invoice_number) VALUES "
                "(current_setting('app.tenant_id')::uuid, :raw, :f, :sup, :d, :q, :u, :up, :a, "
                ":c, :ab, :dt, :gl, :cc, :po, :inv)"
            ),
            {
                "raw": raw_id,
                "f": file_id,
                "sup": ln.supplier_raw,
                "d": ln.description,
                "q": ln.quantity,
                "u": ln.unit,
                "up": ln.unit_price,
                "a": ln.amount,
                "c": ln.currency,
                "ab": amount_base,
                "dt": ln.spend_date,
                "gl": ln.gl_code,
                "cc": ln.cost_center,
                "po": ln.po_number,
                "inv": ln.invoice_number,
            },
        )
        totals[ln.currency] = totals.get(ln.currency, Decimal(0)) + ln.amount
        base_total += amount_base
    skipped: dict[str, int] = {}
    for ref, why, payload in res.skipped:
        skipped[why] = skipped.get(why, 0) + 1
        conn.execute(
            text(
                "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) VALUES "
                "(current_setting('app.tenant_id')::uuid, :f, :r, CAST(:p AS jsonb))"
            ),
            {"f": file_id, "r": ref, "p": json.dumps({**payload, "_skipped": why})},
        )
    # Rows with no usable amount need a human look.
    if skipped.get("no_amount"):
        conn.execute(
            text(
                "INSERT INTO review_item (tenant_id, kind, ref_id, payload_json) VALUES "
                "(current_setting('app.tenant_id')::uuid, 'extraction', :f, CAST(:p AS jsonb))"
            ),
            {
                "f": file_id,
                "p": json.dumps({"reason": "rows without amount", "count": skipped["no_amount"]}),
            },
        )
    stats = {
        "rows_seen": res.rows_seen,
        "rows_imported": len(res.lines),
        "rows_skipped": skipped,
        "totals_by_currency": {k: str(v) for k, v in totals.items()},
        "base_currency": base,
        "total_base": str(base_total),
    }
    record(
        conn,
        actor_type="agent",
        actor_id="worker",
        action="import.completed",
        target_type="source_file",
        target_id=file_id,
        detail={**stats, "by": user_id},
    )
    return stats


def get_file(conn: Connection, file_id: str) -> Any:
    try:
        UUID(file_id)
    except ValueError:
        return None
    return conn.execute(
        text("SELECT * FROM source_file WHERE id = :i"), {"i": file_id}
    ).one_or_none()


def import_pdf(
    conn: Connection,
    storage: StorageBackend,
    file_id: str,
    user_id: str,
    extractor: PdfExtractor,
    llm: LLMClient | None,
) -> dict[str, Any]:
    if llm is None:
        raise ValueError(
            "PDF extraction needs the LLM configured (OLLAMA_API_KEY, LLM_MODEL_STRONG)"
        )
    f = conn.execute(
        text("SELECT storage_key FROM source_file WHERE id = :i"), {"i": file_id}
    ).one()
    with storage.open(f.storage_key) as fh:
        pages = extractor.pages(fh)
    ex = extract_lines(pages, llm)

    base = get_settings().base_currency
    conn.execute(
        text("DELETE FROM review_item WHERE ref_id = :i AND kind = 'extraction'"), {"i": file_id}
    )
    conn.execute(text("DELETE FROM spend_line WHERE source_file_id = :i"), {"i": file_id})
    conn.execute(text("DELETE FROM raw_line WHERE source_file_id = :i"), {"i": file_id})

    def review(reason: str, payload: dict[str, Any]) -> None:
        conn.execute(
            text(
                "INSERT INTO review_item (tenant_id, kind, ref_id, payload_json) VALUES "
                "(current_setting('app.tenant_id')::uuid, 'extraction', :f, CAST(:p AS jsonb))"
            ),
            {"f": file_id, "p": json.dumps({"reason": reason, **payload})},
        )

    factors: dict[str, Decimal] = {}
    total = Decimal(0)
    low = 0
    for pl in ex.lines:
        ln = pl.line
        cur = (ln.currency or base).upper()
        if cur not in factors:
            factors[cur] = fx_factor(conn, cur, base)
        amount = Decimal(str(ln.amount))
        ref = f"p{pl.page} l{pl.index}"
        conf = ln.confidence
        if ln.quantity and ln.unit_price:  # arithmetic cross-check catches OCR digit errors
            expected = Decimal(str(ln.quantity)) * Decimal(str(ln.unit_price))
            if abs(expected - amount) > max(Decimal("0.02"), amount.copy_abs() * Decimal("0.01")):
                conf = min(conf, 0.5)
        raw_id = conn.execute(
            text(
                "INSERT INTO raw_line (tenant_id, source_file_id, row_ref, payload_json) VALUES "
                "(current_setting('app.tenant_id')::uuid, :f, :r, CAST(:p AS jsonb)) RETURNING id"
            ),
            {
                "f": file_id,
                "r": ref,
                "p": json.dumps(
                    {"source_text": ln.source_text, **ln.model_dump(exclude={"source_text"})}
                ),
            },
        ).scalar_one()
        spend_id = conn.execute(
            text(
                "INSERT INTO spend_line (tenant_id, raw_line_id, source_file_id, supplier_raw, "
                "item_description, quantity, unit, unit_price, amount, currency, amount_base, "
                "spend_date, po_number, invoice_number, extract_confidence) VALUES "
                "(current_setting('app.tenant_id')::uuid, :raw, :f, :sup, :d, :q, :u, :up, :a, :c, "
                ":ab, :dt, :po, :inv, :conf) RETURNING id"
            ),
            {
                "raw": raw_id,
                "f": file_id,
                "sup": ln.supplier,
                "d": ln.description,
                "q": ln.quantity,
                "u": ln.unit,
                "up": ln.unit_price,
                "a": amount,
                "c": cur,
                "ab": (amount * factors[cur]).quantize(Decimal("0.0001")),
                "dt": parse_date(ln.date, True),
                "po": ln.po_number,
                "inv": ln.invoice_number,
                "conf": conf,
            },
        ).scalar_one()
        total += amount * factors[cur]
        if conf < LOW_CONFIDENCE:
            low += 1
            review(
                "low extraction confidence",
                {
                    "spend_line_id": str(spend_id),
                    "row_ref": ref,
                    "confidence": conf,
                    "source_text": ln.source_text,
                },
            )
    mismatch = None
    if ex.stated_total is not None and ex.lines:
        diff = abs(total - Decimal(str(ex.stated_total)) * factors.get(base, Decimal(1)))
        if diff > Decimal("0.01"):
            mismatch = {"stated_total": ex.stated_total, "sum_of_lines": str(total)}
            review("lines do not sum to the stated total", mismatch)
    for pg in ex.failed_pages:
        review("page could not be read", {"page": pg})
    if not ex.lines and not ex.failed_pages:
        review("no lines found in document", {})
    stats = {
        "pages": len(pages),
        "rows_imported": len(ex.lines),
        "low_confidence": low,
        "failed_pages": ex.failed_pages,
        "total_base": str(total),
        "base_currency": base,
        "stated_total": ex.stated_total,
        "total_mismatch": mismatch,
    }
    record(
        conn,
        actor_type="agent",
        actor_id="worker",
        action="import.completed",
        target_type="source_file",
        target_id=file_id,
        detail={**stats, "by": user_id},
    )
    return stats
