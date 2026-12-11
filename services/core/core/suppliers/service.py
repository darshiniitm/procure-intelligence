"""User decisions on suppliers: rename, merge, split. Aliases touched become source 'user',
which automatic matching never overrides."""

from typing import Any

from sqlalchemy import Connection, text


class Conflict(Exception):
    pass


def rename(conn: Connection, supplier_id: str, name: str) -> None:
    name = name.strip()
    if not name:
        raise Conflict("name cannot be empty")
    n = conn.execute(
        text("UPDATE supplier SET display_name = :n WHERE id = :i"), {"n": name, "i": supplier_id}
    ).rowcount
    if not n:
        raise Conflict("supplier not found")


def merge(conn: Connection, target_id: str, source_ids: list[str]) -> dict[str, Any]:
    sources = [s for s in dict.fromkeys(source_ids) if s != target_id]
    if not sources:
        raise Conflict("nothing to merge")
    found = conn.execute(
        text("SELECT count(*) FROM supplier WHERE id = ANY(CAST(:ids AS uuid[]))"),
        {"ids": [target_id, *sources]},
    ).scalar_one()
    if found != len(sources) + 1:
        raise Conflict("supplier not found")
    conn.execute(
        text(
            "UPDATE supplier_alias SET supplier_id = :t, source = 'user' "
            "WHERE supplier_id = ANY(CAST(:s AS uuid[]))"
        ),
        {"t": target_id, "s": sources},
    )
    lines = conn.execute(
        text("UPDATE spend_line SET supplier_id = :t WHERE supplier_id = ANY(CAST(:s AS uuid[]))"),
        {"t": target_id, "s": sources},
    ).rowcount
    conn.execute(
        text(
            "UPDATE review_item SET status = 'resolved', resolved_by = 'user' "
            "WHERE kind = 'supplier_merge' AND status = 'open' AND "
            "(payload_json->>'a_supplier' = ANY(:ids) OR payload_json->>'b_supplier' = ANY(:ids))"
        ),
        {"ids": [target_id, *sources]},
    )
    conn.execute(text("DELETE FROM supplier WHERE id = ANY(CAST(:s AS uuid[]))"), {"s": sources})
    return {"merged": len(sources), "lines_moved": lines}


def split(
    conn: Connection, supplier_id: str, alias_ids: list[str], new_name: str | None
) -> dict[str, Any]:
    aliases = conn.execute(
        text(
            "SELECT id, alias_clean, example_raw FROM supplier_alias WHERE supplier_id = :s "
            "ORDER BY created_at"
        ),
        {"s": supplier_id},
    ).all()
    if not aliases:
        raise Conflict("supplier not found")
    chosen = [a for a in aliases if str(a.id) in set(alias_ids)]
    if not chosen or len(chosen) != len(set(alias_ids)):
        raise Conflict("alias does not belong to this supplier")
    if len(chosen) == len(aliases):
        raise Conflict("cannot move every alias; rename the supplier instead")
    name = (new_name or "").strip() or str(chosen[0].example_raw)
    new_id = str(
        conn.execute(
            text(
                "INSERT INTO supplier (tenant_id, display_name) VALUES "
                "(current_setting('app.tenant_id')::uuid, :n) RETURNING id"
            ),
            {"n": name},
        ).scalar_one()
    )
    conn.execute(
        text(
            "UPDATE supplier_alias SET supplier_id = :n, source = 'user' "
            "WHERE id = ANY(CAST(:a AS uuid[]))"
        ),
        {"n": new_id, "a": [str(a.id) for a in chosen]},
    )
    lines = conn.execute(
        text(
            "UPDATE spend_line SET supplier_id = :n WHERE supplier_id = :o "
            "AND supplier_clean = ANY(:c)"
        ),
        {"n": new_id, "o": supplier_id, "c": [str(a.alias_clean) for a in chosen]},
    ).rowcount
    return {"new_supplier_id": new_id, "aliases_moved": len(chosen), "lines_moved": lines}
