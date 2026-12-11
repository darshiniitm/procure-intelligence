from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text

from api.deps import Ctx, get_ctx, require_uploader
from core.audit.log import record
from core.classify import corrections
from core.classify.taxonomy import ensure_taxonomy
from core.queue import defer

router = APIRouter()


def _plain(r: Any) -> dict[str, Any]:
    return {
        k: (str(v) if k == "id" or k.endswith("_id") or k == "created_at" else v)
        for k, v in r._mapping.items()
    }


class Correct(BaseModel):
    category_code: str


class Rule(BaseModel):
    category_code: str
    supplier_id: str | None = None
    description_contains: str | None = None


def _guard(fn: Any, *a: Any) -> Any:
    try:
        return fn(*a)
    except corrections.Conflict as e:
        raise HTTPException(422, str(e)) from e


@router.get("/categories")
def categories(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, Any]]:
    ensure_taxonomy(ctx.conn)
    rows = ctx.conn.execute(
        text(
            "SELECT c.id, c.code, c.name, c.level, p.code AS parent_code FROM category c "
            "LEFT JOIN category p ON p.id = c.parent_id ORDER BY c.code"
        )
    )
    return [_plain(r) for r in rows]


@router.get("/classification/review")
def review_queue(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT r.id, r.payload_json AS item, c.code AS category_code, c.name AS category_name,"
            " (SELECT count(*) FROM spend_line l "
            "WHERE l.item_key = r.payload_json->>'desc_normalized' "
            "AND coalesce(l.supplier_id::text, '') = r.payload_json->>'supplier_key') AS lines "
            "FROM review_item r "
            "LEFT JOIN category c ON c.id::text = r.payload_json->>'category_id' "
            "WHERE r.kind = 'classification' AND r.status = 'open' "
            "ORDER BY lines DESC, r.created_at"
        )
    )
    return [_plain(r) for r in rows]


@router.post("/classification/review/{item_id}/resolve")
def resolve(
    item_id: str, body: Correct, ctx: Annotated[Ctx, Depends(require_uploader)]
) -> dict[str, Any]:
    out: dict[str, Any] = _guard(corrections.resolve_review, ctx.conn, item_id, body.category_code)
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id, action="classification.resolved",
           target_type="review_item", target_id=item_id,
           detail={"category_code": body.category_code})  # fmt: skip
    return out


@router.get("/classification/rules")
def list_rules(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT r.id, r.supplier_id, s.display_name AS supplier, r.description_contains, "
            "c.code AS category_code, c.name AS category_name, r.created_at "
            "FROM classification_rule r JOIN category c ON c.id = r.category_id "
            "LEFT JOIN supplier s ON s.id = r.supplier_id ORDER BY r.created_at"
        )
    )
    return [_plain(r) for r in rows]


@router.post("/classification/rules", status_code=201)
def add_rule(body: Rule, ctx: Annotated[Ctx, Depends(require_uploader)]) -> dict[str, str]:
    contains = (body.description_contains or "").strip() or None
    if not body.supplier_id and not contains:
        raise HTTPException(422, "give a supplier, a text match, or both")
    cat = _guard(corrections.category_id_for, ctx.conn, body.category_code)
    rid = ctx.conn.execute(
        text(
            "INSERT INTO classification_rule (tenant_id, supplier_id, description_contains, "
            "category_id, created_by) VALUES (current_setting('app.tenant_id')::uuid, :s, :d, "
            ":c, :u) RETURNING id"
        ),
        {"s": body.supplier_id, "d": contains, "c": cat, "u": ctx.user_id},
    ).scalar_one()
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id, action="classification.rule_added",
           target_type="classification_rule", target_id=str(rid),
           detail=body.model_dump())  # fmt: skip
    return {"id": str(rid)}


@router.delete("/classification/rules/{rule_id}")
def delete_rule(rule_id: str, ctx: Annotated[Ctx, Depends(require_uploader)]) -> dict[str, str]:
    n = ctx.conn.execute(
        text("DELETE FROM classification_rule WHERE id = :i"), {"i": rule_id}
    ).rowcount
    if not n:
        raise HTTPException(404, "rule not found")
    record(ctx.conn, actor_type="user", actor_id=ctx.user_id, action="classification.rule_removed",
           target_type="classification_rule", target_id=rule_id, detail={})  # fmt: skip
    return {"status": "ok"}


@router.post("/classification/run", status_code=202)
def run(ctx: Annotated[Ctx, Depends(require_uploader)]) -> dict[str, str]:
    defer("classify_lines", tenant_id=ctx.tenant_id)
    return {"status": "queued"}
