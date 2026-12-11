import json
from collections import defaultdict
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import text

from api.deps import Ctx, require_admin
from core.audit.log import record

router = APIRouter(prefix="/eval")
A = Annotated[Ctx, Depends(require_admin)]

TAGS = [
    "wrong_number", "missing_item", "extra_item", "wrong_grouping", "over_merge", "under_merge",
    "wrong_category", "hallucinated_value", "silent_drop", "bad_confidence",
    "wrong_filter_applied", "wrong_ordering", "unclear_output", "error",
]  # fmt: skip


class Rating(BaseModel):
    score: int = Field(ge=0, le=5)
    verdict: Literal["pass", "partial", "fail"]
    tags: list[str] = []
    note: str = ""


def _s(v: Any) -> Any:
    return str(v) if hasattr(v, "hex") or hasattr(v, "isoformat") else v


@router.get("/tags")
def tags(ctx: A) -> list[str]:
    return TAGS


@router.get("/runs")
def runs(ctx: A) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT r.id, r.family, r.label, r.meta_json AS meta, r.created_at, "
            "(SELECT count(*) FROM eval_result e WHERE e.run_id = r.id) AS cases, "
            "(SELECT count(*) FROM eval_result e JOIN eval_rating g ON g.result_id = e.id "
            " AND g.rater = :u WHERE e.run_id = r.id) AS rated, "
            "(SELECT count(*) FROM eval_result e WHERE e.run_id = r.id AND e.auto_pass) "
            " AS auto_pass FROM eval_run r ORDER BY r.created_at DESC"
        ),
        {"u": ctx.user_id},
    )
    return [{k: _s(v) for k, v in r._mapping.items()} for r in rows]


@router.get("/runs/{run_id}/results")
def results(ctx: A, run_id: str, unrated: bool = False) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT e.id, e.case_id, e.coordinates, e.auto_pass, e.error, "
            "(e.request_json->>'question') AS question, (e.request_json->>'shape') AS shape, "
            "g.score, g.verdict FROM eval_result e LEFT JOIN eval_rating g "
            "ON g.result_id = e.id AND g.rater = :u WHERE e.run_id::text = :r "
            "ORDER BY e.case_id"
        ),
        {"u": ctx.user_id, "r": run_id},
    )
    out = [{k: _s(v) for k, v in r._mapping.items()} for r in rows]
    return [r for r in out if r["score"] is None] if unrated else out


@router.get("/results/{result_id}")
def result(ctx: A, result_id: str) -> dict[str, Any]:
    r = ctx.conn.execute(
        text(
            "SELECT e.id, e.run_id, e.case_id, e.coordinates, e.request_json AS request, "
            "e.golden_json AS golden, e.actual_json AS actual, e.auto_diff, e.auto_pass, e.error, "
            "g.score, g.verdict, g.tags, g.note FROM eval_result e LEFT JOIN eval_rating g "
            "ON g.result_id = e.id AND g.rater = :u WHERE e.id::text = :i"
        ),
        {"u": ctx.user_id, "i": result_id},
    ).first()
    if r is None:
        raise HTTPException(404, "result not found")
    return {k: _s(v) for k, v in r._mapping.items()}


@router.put("/results/{result_id}/rating")
def rate(ctx: A, result_id: str, body: Rating) -> dict[str, str]:
    bad = [t for t in body.tags if t not in TAGS]
    if bad:
        raise HTTPException(422, f"unknown tags: {', '.join(bad)}")
    if body.score == 5 and body.tags:
        raise HTTPException(422, "a score of 5 has no failure tags")
    found = ctx.conn.execute(
        text("SELECT id FROM eval_result WHERE id::text = :i"), {"i": result_id}
    ).scalar()
    if found is None:
        raise HTTPException(404, "result not found")
    ctx.conn.execute(
        text(
            "INSERT INTO eval_rating (tenant_id, result_id, rater, score, verdict, tags, note) "
            "VALUES (current_setting('app.tenant_id')::uuid, :r, :u, :s, :v, :t, :n) "
            "ON CONFLICT (result_id, rater) DO UPDATE SET score = :s, verdict = :v, tags = :t, "
            "note = :n, rated_at = now()"
        ),
        {"r": found, "u": ctx.user_id, "s": body.score, "v": body.verdict, "t": body.tags,
         "n": body.note},
    )  # fmt: skip
    record(
        ctx.conn,
        actor_type="user",
        actor_id=ctx.user_id,
        action="eval.rated",
        target_type="eval_result",
        target_id=result_id,
        detail={"score": body.score},
    )
    return {"status": "saved"}


def _rated(ctx: Ctx, run_id: str) -> list[dict[str, Any]]:
    rows = ctx.conn.execute(
        text(
            "SELECT e.case_id, e.coordinates, e.auto_pass, g.score, g.verdict, g.tags "
            "FROM eval_result e LEFT JOIN eval_rating g ON g.result_id = e.id AND g.rater = :u "
            "WHERE e.run_id::text = :r"
        ),
        {"u": ctx.user_id, "r": run_id},
    )
    return [dict(r._mapping) for r in rows]


def _agg(rows: list[dict[str, Any]]) -> dict[str, Any]:
    rated = [r for r in rows if r["score"] is not None]
    n = len(rows)
    return {
        "cases": n,
        "rated": len(rated),
        "mean_score": round(sum(r["score"] for r in rated) / len(rated), 2) if rated else None,
        "pass_rate": (
            round(sum(r["verdict"] == "pass" for r in rated) / len(rated), 3) if rated else None
        ),
        "auto_pass_rate": round(sum(bool(r["auto_pass"]) for r in rows) / n, 3) if n else None,
    }


@router.get("/runs/{run_id}/report")
def report(ctx: A, run_id: str) -> dict[str, Any]:
    rows = _rated(ctx, run_id)
    by: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in rows:
        for dim, val in r["coordinates"].items():
            if val != "n/a":
                by[(dim, val)].append(r)
    cells = [{"dimension": d, "value": v, **_agg(g)} for (d, v), g in by.items()]
    cells.sort(key=lambda c: (c["mean_score"] is None, c["mean_score"] or 0, c["dimension"]))
    tags: dict[str, int] = defaultdict(int)
    for r in rows:
        for t in r["tags"] or []:
            tags[t] += 1
    return {"overall": _agg(rows), "cells": cells, "tags": dict(tags)}


@router.get("/runs/{run_id}/export")
def export(ctx: A, run_id: str) -> Response:
    rows = ctx.conn.execute(
        text(
            "SELECT e.case_id, e.family, e.coordinates, e.request_json AS request, "
            "e.golden_json AS golden, e.actual_json AS actual, e.auto_diff, e.auto_pass, "
            "g.rater, g.score, g.verdict, g.tags, g.note FROM eval_result e "
            "LEFT JOIN eval_rating g ON g.result_id = e.id WHERE e.run_id::text = :r "
            "ORDER BY e.case_id, g.rater"
        ),
        {"r": run_id},
    )
    body = "\n".join(json.dumps(dict(r._mapping), default=str) for r in rows) + "\n"
    return Response(
        body,
        media_type="application/x-ndjson",
        headers={"Content-Disposition": f'attachment; filename="eval-{run_id}.jsonl"'},
    )
