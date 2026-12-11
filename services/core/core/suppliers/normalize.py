"""Supplier normalization: rules, then embeddings, then an LLM yes/no for the grey zone.

Order of authority: user decisions (alias source 'user') > exact cleaned-name match >
embedding similarity >= threshold > LLM verdict in the grey zone > review queue.
Existing aliases are never rewritten here, so user decisions always win.
"""

import json
import logging
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import Connection, text

from core.config import Settings, get_settings
from core.llm.client import LLMClient
from core.llm.prompt_loader import load_prompt
from core.llm.types import LLMError
from core.suppliers.clean import clean_name

log = logging.getLogger(__name__)
DIMS = 768
BATCH = 64


class MatchVerdict(BaseModel):
    verdict: Literal["same", "different", "unsure"]
    reason: str = ""


@dataclass
class Stats:
    names: int = 0
    exact: int = 0
    by_embedding: int = 0
    by_llm: int = 0
    new_suppliers: int = 0
    to_review: int = 0
    embedded: bool = False
    detail: list[str] = field(default_factory=list)


def _vec(v: list[float]) -> str:
    return "[" + ",".join(f"{x:.7f}" for x in v) + "]"


def _new_supplier(conn: Connection, name: str) -> str:
    return str(
        conn.execute(
            text(
                "INSERT INTO supplier (tenant_id, display_name) VALUES "
                "(current_setting('app.tenant_id')::uuid, :n) RETURNING id"
            ),
            {"n": name},
        ).scalar_one()
    )


def _add_alias(
    conn: Connection,
    supplier_id: str,
    clean: str,
    example: str,
    source: str,
    vec: list[float] | None,
    sim: float | None = None,
    reason: str | None = None,
) -> None:
    conn.execute(
        text(
            "INSERT INTO supplier_alias (tenant_id, supplier_id, alias_clean, example_raw, "
            "source, similarity, reason, embedding) VALUES "
            "(current_setting('app.tenant_id')::uuid, :s, :c, :e, :src, :sim, :r, "
            "CAST(:v AS vector)) ON CONFLICT (tenant_id, alias_clean) DO NOTHING"
        ),
        {
            "s": supplier_id, "c": clean, "e": example, "src": source, "sim": sim, "r": reason,
            "v": _vec(vec) if vec else None,
        },
    )  # fmt: skip


def _nearest(conn: Connection, vec: list[float]) -> tuple[str, str, float] | None:
    row = conn.execute(
        text(
            "SELECT supplier_id, alias_clean, 1 - (embedding <=> CAST(:v AS vector)) AS sim "
            "FROM supplier_alias WHERE embedding IS NOT NULL "
            "ORDER BY embedding <=> CAST(:v AS vector) LIMIT 1"
        ),
        {"v": _vec(vec)},
    ).one_or_none()
    return None if row is None else (str(row[0]), str(row[1]), float(row[2]))


def _judge(llm: LLMClient | None, a: str, b: str) -> MatchVerdict:
    if llm is None:
        return MatchVerdict(verdict="unsure", reason="no LLM available")
    prompt, version = load_prompt("supplier_match")
    try:
        return llm.complete(
            "supplier_match",
            [
                {"role": "system", "content": prompt},
                {"role": "user", "content": f"Name A: {a}\nName B: {b}"},
            ],
            MatchVerdict,
            version,
        )
    except LLMError as e:
        return MatchVerdict(verdict="unsure", reason=f"LLM unavailable: {type(e).__name__}")


def _display(raws: list[str]) -> str:
    return raws[0].strip()  # raws are ordered most frequent first


def normalize_suppliers(
    conn: Connection, llm: LLMClient | None, settings: Settings | None = None
) -> Stats:
    s = settings or get_settings()
    st = Stats()
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(current_setting('app.tenant_id')))"))
    rows = conn.execute(
        text(
            "SELECT supplier_raw, count(*) AS n FROM spend_line WHERE supplier_id IS NULL "
            "AND supplier_raw IS NOT NULL AND btrim(supplier_raw) <> '' "
            "GROUP BY supplier_raw ORDER BY n DESC, supplier_raw"
        )
    ).all()
    groups: dict[str, list[str]] = {}  # cleaned name -> raw variants, most frequent first
    for raw, _n in rows:
        groups.setdefault(clean_name(raw), []).append(raw)
    st.names = len(groups)
    if not groups:
        return st

    existing = {
        r[0]: str(r[1])
        for r in conn.execute(
            text("SELECT alias_clean, supplier_id FROM supplier_alias WHERE alias_clean = ANY(:c)"),
            {"c": list(groups)},
        )
    }
    assigned: dict[str, str] = {}
    for clean in groups:
        if clean in existing:
            assigned[clean] = existing[clean]
            st.exact += 1
    new = [c for c in groups if c not in assigned]

    vecs: dict[str, list[float]] = {}
    if new and llm is not None and s.embed_model:
        try:
            for i in range(0, len(new), BATCH):
                chunk = new[i : i + BATCH]
                out = llm.embed(chunk)
                for c, v in zip(chunk, out, strict=True):
                    if len(v) != DIMS:
                        raise LLMError(f"embedding has {len(v)} dims, expected {DIMS}")
                    vecs[c] = v
            st.embedded = True
        except LLMError as e:
            log.warning("embedding unavailable, only exact matching applied: %s", e)
            st.detail.append(f"embedding unavailable: {e}")
            vecs = {}

    for clean in new:
        raws = groups[clean]
        example = _display(raws)
        vec = vecs.get(clean)
        nb = _nearest(conn, vec) if vec else None
        if nb is not None and nb[2] >= s.supplier_merge_threshold:
            _add_alias(conn, nb[0], clean, example, "embedding", vec, nb[2])
            assigned[clean] = nb[0]
            st.by_embedding += 1
        elif nb is not None and nb[2] >= s.supplier_grey_low:
            verdict = _judge(llm, nb[1], clean)
            if verdict.verdict == "same":
                _add_alias(conn, nb[0], clean, example, "llm", vec, nb[2], verdict.reason)
                assigned[clean] = nb[0]
                st.by_llm += 1
            else:
                sid = _new_supplier(conn, example)
                _add_alias(conn, sid, clean, example, "exact", vec, None, verdict.reason)
                assigned[clean] = sid
                st.new_suppliers += 1
                if verdict.verdict == "unsure":
                    st.to_review += 1
                    conn.execute(
                        text(
                            "INSERT INTO review_item (tenant_id, kind, ref_id, payload_json) "
                            "VALUES (current_setting('app.tenant_id')::uuid, 'supplier_merge', "
                            ":ref, CAST(:p AS jsonb))"
                        ),
                        {
                            "ref": sid,
                            "p": json.dumps(
                                {
                                    "a_supplier": nb[0], "a_name": nb[1],
                                    "b_supplier": sid, "b_name": clean,
                                    "similarity": round(nb[2], 4), "reason": verdict.reason,
                                }
                            ),
                        },
                    )  # fmt: skip
        else:
            sid = _new_supplier(conn, example)
            _add_alias(conn, sid, clean, example, "exact", vec)
            assigned[clean] = sid
            st.new_suppliers += 1

    for clean, sid in assigned.items():
        conn.execute(
            text(
                "UPDATE spend_line SET supplier_id = :s, supplier_clean = :c "
                "WHERE supplier_id IS NULL AND supplier_raw = ANY(:raws)"
            ),
            {"s": sid, "c": clean, "raws": groups[clean]},
        )
    return st
