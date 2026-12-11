"""Spend classification. Order: user rule, then cache, then LLM in batches.

A (normalized description, supplier) pair is classified once and cached, so re-running on
unchanged data makes no LLM calls. Low-confidence results land in the review queue; a user
correction updates the cache and the few-shot pool used by later LLM calls.
"""

import json
import logging
import re
from dataclasses import dataclass, field

from pydantic import BaseModel, Field
from sqlalchemy import Connection, text

from core.classify.taxonomy import ensure_taxonomy, leaf_paths
from core.config import Settings, get_settings
from core.llm.client import LLMClient
from core.llm.prompt_loader import load_prompt
from core.llm.types import LLMError

log = logging.getLogger(__name__)
FEWSHOT = 10


class Item(BaseModel):
    i: int
    code: str
    confidence: float = Field(ge=0, le=1)


class Batch(BaseModel):
    items: list[Item]


@dataclass
class Stats:
    lines: int = 0
    groups: int = 0
    by_rule: int = 0
    by_cache: int = 0
    by_llm: int = 0
    llm_calls: int = 0
    to_review: int = 0
    skipped_no_description: int = 0
    pending: int = 0
    detail: list[str] = field(default_factory=list)


def norm_desc(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s.lower())).strip()


@dataclass
class Group:
    key: tuple[str, str]  # (normalized description, supplier_key)
    description: str
    supplier_name: str
    unit: str
    line_ids: list[str]
    category_id: str | None = None
    confidence: float = 0.0
    source: str = ""


def _corrections(conn: Connection) -> str:
    rows = conn.execute(
        text(
            "SELECT e.description, e.supplier_name, c.code FROM classification_example e "
            "JOIN category c ON c.id = e.category_id ORDER BY e.created_at DESC LIMIT :n"
        ),
        {"n": FEWSHOT},
    ).all()
    if not rows:
        return ""
    lines = [f'- "{r[0]}"' + (f" (supplier {r[1]})" if r[1] else "") + f" -> {r[2]}" for r in rows]
    return (
        "- The user corrected earlier results as follows; follow these:\n" + "\n".join(lines) + "\n"
    )


def _system_prompt(conn: Connection) -> tuple[str, str]:
    body, version = load_prompt("classify")
    tax = "\n".join(f"{c}: {p}" for c, p in leaf_paths().items())
    return body.replace("{taxonomy}", tax).replace("{corrections}", _corrections(conn)), version


def _load_groups(conn: Connection) -> tuple[list[Group], int]:
    rows = conn.execute(
        text(
            "SELECT l.id, l.item_description, l.supplier_id, s.display_name, l.unit "
            "FROM spend_line l LEFT JOIN supplier s ON s.id = l.supplier_id "
            "WHERE l.class_source IS NULL ORDER BY l.created_at, l.id"
        )
    ).all()
    groups: dict[tuple[str, str], Group] = {}
    skipped = 0
    for lid, desc, sid, sname, unit in rows:
        key_desc = norm_desc(desc or "")
        if not key_desc:
            skipped += 1
            continue
        key = (key_desc, str(sid) if sid else "")
        g = groups.setdefault(key, Group(key, desc, sname or "", unit or "", []))
        g.line_ids.append(str(lid))
    return list(groups.values()), skipped


def _apply_rules(conn: Connection, groups: list[Group]) -> None:
    rules = conn.execute(
        text(
            "SELECT supplier_id, lower(description_contains), category_id FROM "
            "classification_rule ORDER BY (supplier_id IS NOT NULL AND description_contains IS "
            "NOT NULL) DESC, created_at"
        )
    ).all()
    for g in groups:
        for sid, contains, cat in rules:
            if sid is not None and str(sid) != g.key[1]:
                continue
            if contains and norm_desc(contains) not in g.key[0]:
                continue
            g.category_id, g.confidence, g.source = str(cat), 1.0, "rule"
            break


def _apply_cache(conn: Connection, groups: list[Group]) -> None:
    todo = [g for g in groups if not g.source]
    if not todo:
        return
    cache = {
        (r[0], r[1]): (str(r[2]), float(r[3]))
        for r in conn.execute(
            text(
                "SELECT desc_normalized, supplier_key, category_id, confidence "
                "FROM classification_cache WHERE desc_normalized = ANY(:d)"
            ),
            {"d": [g.key[0] for g in todo]},
        )
    }
    for g in todo:
        if g.key in cache:
            g.category_id, g.confidence = cache[g.key]
            g.source = "cache"


def _classify_batch(
    llm: LLMClient, system: str, version: str, batch: list[Group], valid: dict[str, str]
) -> dict[int, tuple[str | None, float]]:
    payload = [
        {"i": i, "description": g.description, "supplier": g.supplier_name, "unit": g.unit}
        for i, g in enumerate(batch)
    ]
    out = llm.complete(
        "classification",
        [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ],
        Batch,
        version,
    )
    res: dict[int, tuple[str | None, float]] = {}
    for it in out.items:
        if 0 <= it.i < len(batch):
            res[it.i] = (valid.get(it.code), it.confidence if it.code in valid else 0.0)
    return res


def classify_lines(
    conn: Connection, llm: LLMClient | None, settings: Settings | None = None
) -> Stats:
    s = settings or get_settings()
    st = Stats()
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext(current_setting('app.tenant_id')))"))
    code_to_id = ensure_taxonomy(conn)
    leaves = leaf_paths()
    valid = {c: code_to_id[c] for c in leaves}

    groups, st.skipped_no_description = _load_groups(conn)
    st.groups = len(groups)
    st.lines = sum(len(g.line_ids) for g in groups)
    if not groups:
        return st

    _apply_rules(conn, groups)
    _apply_cache(conn, groups)
    st.by_rule = sum(g.source == "rule" for g in groups)
    st.by_cache = sum(g.source == "cache" for g in groups)

    misses = [g for g in groups if not g.source]
    if misses and llm is not None:
        system, version = _system_prompt(conn)
        for i in range(0, len(misses), s.classify_batch):
            batch = misses[i : i + s.classify_batch]
            st.llm_calls += 1
            try:
                res = _classify_batch(llm, system, version, batch, valid)
            except LLMError as e:
                log.warning("classification batch failed: %s", e)
                st.detail.append(f"batch failed: {e}")
                continue
            for j, g in enumerate(batch):
                if j not in res:
                    continue  # model skipped it; stays unclassified and is retried next run
                code_id, conf = res[j]
                g.category_id, g.confidence, g.source = code_id, conf, "llm"
                st.by_llm += 1
                if code_id:
                    conn.execute(
                        text(
                            "INSERT INTO classification_cache (tenant_id, desc_normalized, "
                            "supplier_key, category_id, confidence, source, model, prompt_version)"
                            " VALUES (current_setting('app.tenant_id')::uuid, :d, :k, :c, :f, "
                            "'llm', :m, :v) ON CONFLICT (tenant_id, desc_normalized, supplier_key)"
                            " DO NOTHING"
                        ),
                        {
                            "d": g.key[0], "k": g.key[1], "c": code_id, "f": conf,
                            "m": s.llm_model_fast, "v": version,
                        },
                    )  # fmt: skip
    elif misses:
        st.detail.append("no LLM configured: lines left unclassified")

    for g in groups:
        if not g.source:
            st.pending += len(g.line_ids)
            continue
        conn.execute(
            text(
                "UPDATE spend_line SET category_id = :c, class_confidence = :f, "
                "class_source = :s, item_key = :k WHERE id = ANY(CAST(:ids AS uuid[]))"
            ),
            {
                "c": g.category_id,
                "f": g.confidence,
                "s": g.source,
                "k": g.key[0],
                "ids": g.line_ids,
            },
        )
        if g.source != "rule" and g.confidence < s.classify_threshold:
            _ensure_review(conn, g)
            st.to_review += 1
    return st


def _ensure_review(conn: Connection, g: Group) -> None:
    key = f"{g.key[0]}|{g.key[1]}"
    if conn.execute(
        text(
            "SELECT 1 FROM review_item WHERE kind = 'classification' AND status = 'open' "
            "AND payload_json->>'key' = :k"
        ),
        {"k": key},
    ).first():
        return
    conn.execute(
        text(
            "INSERT INTO review_item (tenant_id, kind, ref_id, payload_json) VALUES "
            "(current_setting('app.tenant_id')::uuid, 'classification', :ref, CAST(:p AS jsonb))"
        ),
        {
            "ref": g.line_ids[0],
            "p": json.dumps(
                {"key": key, "desc_normalized": g.key[0], "supplier_key": g.key[1],
                 "description": g.description, "supplier": g.supplier_name,
                 "category_id": g.category_id, "confidence": round(g.confidence, 3)}
            ),
        },
    )  # fmt: skip
