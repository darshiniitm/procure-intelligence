from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import text

from api.deps import Ctx, get_ctx
from core.classify.taxonomy import ensure_taxonomy
from core.cube import queries as q

router = APIRouter(prefix="/analytics")

DatePart = date | None


def filters(
    date_from: DatePart = None,
    date_to: DatePart = None,
    business_unit: str | None = None,
    category: str | None = None,
) -> q.Filters:
    return q.Filters(date_from, date_to, business_unit or None, category or None)


F = Annotated[q.Filters, Depends(filters)]
C = Annotated[Ctx, Depends(get_ctx)]


@router.get("/filters")
def filter_options(ctx: C) -> dict[str, Any]:
    ensure_taxonomy(ctx.conn)
    bus = [
        str(r[0])
        for r in ctx.conn.execute(
            text("SELECT DISTINCT business_unit FROM v_spend_cube ORDER BY 1")
        )
    ]
    cats = [
        {"code": r.code, "name": r.name, "level": r.level}
        for r in ctx.conn.execute(text("SELECT code, name, level FROM category ORDER BY code"))
    ]
    return {"business_units": bus, "categories": cats}


@router.get("/summary")
def summary(ctx: C, f: F) -> dict[str, Any]:
    return q.summary(q.load(ctx.conn, f))


@router.get("/category-tree")
def category_tree(ctx: C, f: F) -> list[dict[str, Any]]:
    return q.category_tree(q.load(ctx.conn, f))


@router.get("/top-suppliers")
def top_suppliers(ctx: C, f: F, limit: int = 20) -> list[dict[str, Any]]:
    return q.top_suppliers(q.load(ctx.conn, f), limit)


@router.get("/supplier-count")
def supplier_count(ctx: C, f: F, level: int = 3) -> list[dict[str, Any]]:
    return q.supplier_count(q.load(ctx.conn, f), level)


@router.get("/items")
def items(ctx: C, f: F) -> list[dict[str, Any]]:
    return q.items(q.load(ctx.conn, f))


@router.get("/price-trend")
def price_trend(ctx: C, f: F, item_key: str) -> list[dict[str, Any]]:
    return q.price_trend(q.load(ctx.conn, f), item_key)


@router.get("/tail-spend")
def tail_spend(ctx: C, f: F, threshold: float = q.TAIL_THRESHOLD) -> dict[str, Any]:
    if not 0 < threshold < 1:
        raise HTTPException(422, "threshold must be between 0 and 1")
    return q.tail_spend(q.load(ctx.conn, f), threshold)


@router.get("/lines")
def lines(
    ctx: C,
    f: F,
    supplier_id: str | None = None,
    item_key: str | None = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    file_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> dict[str, Any]:
    f.supplier_id, f.item_key, f.month, f.file_id = supplier_id, item_key, month, file_id
    return q.drill_lines(ctx.conn, f, limit, offset)


@router.get("/lines/{line_id}/source")
def source(ctx: C, line_id: str) -> dict[str, Any]:
    found = q.source_of(ctx.conn, line_id)
    if found is None:
        raise HTTPException(404, "line not found")
    return found


@router.get("/export/{name}")
def export(
    ctx: C,
    f: F,
    name: str,
    item_key: str | None = None,
    supplier_id: str | None = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    level: int = 3,
) -> Response:
    f.supplier_id, f.item_key, f.month = supplier_id, item_key, month
    rows: list[dict[str, Any]]
    if name == "lines":
        rows = q.drill_lines(ctx.conn, f, limit=500, offset=0)["rows"]
        # Export the full set, not just the first page.
        total = q.drill_lines(ctx.conn, f, limit=1)["total_lines"]
        off = 500
        while off < total:
            rows += q.drill_lines(ctx.conn, f, limit=500, offset=off)["rows"]
            off += 500
    else:
        db = q.load(ctx.conn, f)
        if name == "category-tree":
            rows = q.category_tree(db)
        elif name == "top-suppliers":
            rows = q.top_suppliers(db, 500)
        elif name == "supplier-count":
            rows = q.supplier_count(db, level)
        elif name == "tail-spend":
            rows = q.tail_spend(db)["rows"]
        elif name == "price-trend":
            if not item_key:
                raise HTTPException(422, "item_key is required")
            rows = q.price_trend(db, item_key)
        else:
            raise HTTPException(404, "unknown view")
    return Response(
        q.to_csv(rows),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
    )
