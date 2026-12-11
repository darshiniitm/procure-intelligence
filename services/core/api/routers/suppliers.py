from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text

from api.deps import Ctx, get_ctx, require_uploader
from core.audit.log import record
from core.queue import defer
from core.suppliers import service

router = APIRouter(prefix="/suppliers")


def _plain(r: Any) -> dict[str, Any]:
    return {
        k: (str(v) if k == "id" or k.endswith("_id") or k == "created_at" else v)
        for k, v in r._mapping.items()
    }


class Rename(BaseModel):
    display_name: str


class Merge(BaseModel):
    target_id: str
    source_ids: list[str]


class Split(BaseModel):
    alias_ids: list[str]
    new_name: str | None = None


class Resolve(BaseModel):
    action: str  # merge | separate


def _guard(fn: Any, *a: Any) -> Any:
    try:
        return fn(*a)
    except service.Conflict as e:
        raise HTTPException(422, str(e)) from e


@router.get("")
def list_suppliers(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT s.id, s.display_name, "
            "(SELECT count(*) FROM supplier_alias a WHERE a.supplier_id = s.id) AS aliases, "
            "count(l.id) AS lines, coalesce(sum(l.amount_base), 0)::float AS spend_base, "
            "EXISTS (SELECT 1 FROM review_item r WHERE r.kind = 'supplier_merge' "
            "  AND r.status = 'open' AND (r.payload_json->>'a_supplier' = s.id::text "
            "  OR r.payload_json->>'b_supplier' = s.id::text)) AS needs_review "
            "FROM supplier s LEFT JOIN spend_line l ON l.supplier_id = s.id "
            "GROUP BY s.id ORDER BY spend_base DESC, s.display_name"
        )
    )
    return [_plain(r) for r in rows]


@router.get("/review")
def review_queue(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT r.id, r.payload_json AS pair, r.created_at, "
            "(SELECT display_name FROM supplier WHERE id::text = r.payload_json->>'a_supplier') "
            "  AS a_display, "
            "(SELECT display_name FROM supplier WHERE id::text = r.payload_json->>'b_supplier') "
            "  AS b_display "
            "FROM review_item r WHERE r.kind = 'supplier_merge' AND r.status = 'open' "
            "ORDER BY r.created_at"
        )
    )
    return [_plain(r) for r in rows]


@router.post("/normalize", status_code=202)
def normalize(ctx: Annotated[Ctx, Depends(require_uploader)]) -> dict[str, str]:
    defer("normalize_suppliers", tenant_id=ctx.tenant_id)
    return {"status": "queued"}


@router.post("/merge")
def merge_suppliers(body: Merge, ctx: Annotated[Ctx, Depends(require_uploader)]) -> dict[str, Any]:
    out: dict[str, Any] = _guard(service.merge, ctx.conn, body.target_id, body.source_ids)
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id, action="supplier.merged",
           target_type="supplier", target_id=body.target_id,
           detail={"sources": body.source_ids})  # fmt: skip
    return out


@router.post("/review/{item_id}/resolve")
def resolve_review(
    item_id: str, body: Resolve, ctx: Annotated[Ctx, Depends(require_uploader)]
) -> dict[str, Any]:
    if body.action not in ("merge", "separate"):
        raise HTTPException(422, "action must be merge or separate")
    item = ctx.conn.execute(
        text(
            "SELECT payload_json FROM review_item WHERE id = :i AND kind = 'supplier_merge' "
            "AND status = 'open'"
        ),
        {"i": item_id},
    ).one_or_none()
    if item is None:
        raise HTTPException(404, "review item not found")
    pair = item.payload_json
    out: dict[str, Any] = {"status": "ok"}
    if body.action == "merge":
        out = _guard(service.merge, ctx.conn, pair["a_supplier"], [pair["b_supplier"]])
    ctx.conn.execute(
        text("UPDATE review_item SET status = 'resolved', resolved_by = 'user' WHERE id = :i"),
        {"i": item_id},
    )
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id,
           action=f"supplier.review_{body.action}", target_type="review_item",
           target_id=item_id, detail=pair)  # fmt: skip
    return out


@router.get("/{supplier_id}")
def get_supplier(supplier_id: str, ctx: Annotated[Ctx, Depends(get_ctx)]) -> dict[str, Any]:
    sup = ctx.conn.execute(
        text("SELECT id, display_name, created_at FROM supplier WHERE id = :i"),
        {"i": supplier_id},
    ).one_or_none()
    if sup is None:
        raise HTTPException(404, "supplier not found")
    aliases = ctx.conn.execute(
        text(
            "SELECT a.id, a.alias_clean, a.example_raw, a.source, "
            "a.similarity::float AS similarity, a.reason, "
            "(SELECT count(*) FROM spend_line l WHERE l.supplier_id = a.supplier_id "
            "AND l.supplier_clean = a.alias_clean) AS lines "
            "FROM supplier_alias a WHERE a.supplier_id = :i ORDER BY lines DESC, a.alias_clean"
        ),
        {"i": supplier_id},
    )
    return {**_plain(sup), "aliases": [_plain(a) for a in aliases]}


@router.patch("/{supplier_id}")
def rename_supplier(
    supplier_id: str, body: Rename, ctx: Annotated[Ctx, Depends(require_uploader)]
) -> dict[str, str]:
    _guard(service.rename, ctx.conn, supplier_id, body.display_name)
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id, action="supplier.renamed",
           target_type="supplier", target_id=supplier_id,
           detail={"name": body.display_name})  # fmt: skip
    return {"status": "ok"}


@router.post("/{supplier_id}/split")
def split_supplier(
    supplier_id: str, body: Split, ctx: Annotated[Ctx, Depends(require_uploader)]
) -> dict[str, Any]:
    out: dict[str, Any] = _guard(
        service.split, ctx.conn, supplier_id, body.alias_ids, body.new_name
    )
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id, action="supplier.split",
           target_type="supplier", target_id=supplier_id,
           detail={"aliases": body.alias_ids, "new": out["new_supplier_id"]})  # fmt: skip
    return out
