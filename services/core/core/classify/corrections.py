"""User decisions on classification: they win over rules, cache and the model."""

import json
from typing import Any

from sqlalchemy import Connection, text

from core.classify.taxonomy import ensure_taxonomy, leaf_paths


class Conflict(Exception):
    pass


def category_id_for(conn: Connection, code: str) -> str:
    if code not in leaf_paths():
        raise Conflict("choose a level 3 category code")
    return ensure_taxonomy(conn)[code]


def correct_group(
    conn: Connection, desc_normalized: str, supplier_key: str, code: str, description: str,
    supplier_name: str | None,
) -> dict[str, Any]:  # fmt: skip
    """Apply `code` to every line with this (description, supplier) and teach the system."""
    cat = category_id_for(conn, code)
    lines = conn.execute(
        text(
            "UPDATE spend_line SET category_id = :c, class_confidence = 1, class_source = 'user', "
            "item_key = :d WHERE class_source IS DISTINCT FROM 'rule' AND item_key = :d "
            "AND coalesce(supplier_id::text, '') = :k"
        ),
        {"c": cat, "d": desc_normalized, "k": supplier_key},
    ).rowcount
    conn.execute(
        text(
            "INSERT INTO classification_cache (tenant_id, desc_normalized, supplier_key, "
            "category_id, confidence, source) VALUES (current_setting('app.tenant_id')::uuid, "
            ":d, :k, :c, 1, 'user') ON CONFLICT (tenant_id, desc_normalized, supplier_key) "
            "DO UPDATE SET category_id = :c, confidence = 1, source = 'user', updated_at = now()"
        ),
        {"d": desc_normalized, "k": supplier_key, "c": cat},
    )
    conn.execute(
        text(
            "INSERT INTO classification_example (tenant_id, description, supplier_name, "
            "category_id) VALUES (current_setting('app.tenant_id')::uuid, :d, :s, :c)"
        ),
        {"d": description, "s": supplier_name, "c": cat},
    )
    conn.execute(
        text(
            "UPDATE review_item SET status = 'resolved', resolved_by = 'user' WHERE "
            "kind = 'classification' AND status = 'open' AND payload_json->>'key' = :k"
        ),
        {"k": f"{desc_normalized}|{supplier_key}"},
    )
    return {"lines_updated": lines, "category_id": cat}


def resolve_review(conn: Connection, item_id: str, code: str) -> dict[str, Any]:
    row = conn.execute(
        text(
            "SELECT payload_json FROM review_item WHERE id = :i AND kind = 'classification' "
            "AND status = 'open'"
        ),
        {"i": item_id},
    ).one_or_none()
    if row is None:
        raise Conflict("review item not found")
    p = row.payload_json if isinstance(row.payload_json, dict) else json.loads(row.payload_json)
    return correct_group(
        conn, p["desc_normalized"], p["supplier_key"], code, p["description"], p.get("supplier")
    )
