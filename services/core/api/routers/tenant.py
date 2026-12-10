from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from api.deps import Ctx, get_ctx, require_admin
from core.audit.log import record

router = APIRouter()


class InviteIn(BaseModel):
    email: EmailStr
    role: Literal["admin", "buyer", "viewer"]


@router.get("/me")
def me(ctx: Annotated[Ctx, Depends(get_ctx)]) -> dict[str, str]:
    return {"user_id": ctx.user_id, "tenant_id": ctx.tenant_id, "role": ctx.role}


@router.get("/members")
def members(ctx: Annotated[Ctx, Depends(get_ctx)]) -> list[dict[str, str]]:
    rows = ctx.conn.execute(
        text(
            "SELECT u.id, u.email, u.name, m.role FROM membership m "
            'JOIN "user" u ON u.id = m.user_id ORDER BY u.email'
        )
    ).mappings()
    return [{k: str(v) for k, v in r.items()} for r in rows]


@router.get("/invites")
def invites(ctx: Annotated[Ctx, Depends(require_admin)]) -> list[dict[str, str]]:
    rows = ctx.conn.execute(
        text("SELECT id, email, role, status FROM invitation ORDER BY created_at DESC")
    ).mappings()
    return [{k: str(v) for k, v in r.items()} for r in rows]


@router.post("/invites", status_code=201)
def create_invite(body: InviteIn, ctx: Annotated[Ctx, Depends(require_admin)]) -> dict[str, str]:
    try:
        with ctx.conn.begin_nested():
            inv_id = ctx.conn.execute(
                text(
                    "INSERT INTO invitation (tenant_id, email, role, invited_by) "
                    "VALUES (current_setting('app.tenant_id')::uuid, :e, :r, :u) RETURNING id"
                ),
                {"e": body.email, "r": body.role, "u": ctx.user_id},
            ).scalar_one()
    except IntegrityError as e:
        raise HTTPException(409, "pending invite already exists for this email") from e
    record(
        ctx.conn,
        actor_type="user",
        actor_id=ctx.user_id,
        action="invite.created",
        target_type="invitation",
        target_id=str(inv_id),
        detail={"email": body.email, "role": body.role},
    )
    return {"id": str(inv_id), "email": body.email, "role": body.role}


@router.get("/audit")
def audit(ctx: Annotated[Ctx, Depends(require_admin)]) -> list[dict[str, str]]:
    rows = ctx.conn.execute(
        text(
            "SELECT created_at, actor_type, actor_id, action, target_type, target_id "
            "FROM audit_event ORDER BY created_at DESC LIMIT 200"
        )
    ).mappings()
    return [{k: str(v) for k, v in r.items()} for r in rows]
