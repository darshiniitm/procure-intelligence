from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy import Connection, text

from core.config import get_settings
from core.db.session import get_engine

ROLES = ("admin", "buyer", "viewer")


@dataclass
class Ctx:
    user_id: str
    tenant_id: str
    role: str
    conn: Connection


def _claims(authorization: str | None) -> dict[str, str]:
    secret = get_settings().auth_jwt_secret
    if not secret:
        raise HTTPException(500, "auth not configured")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing token")
    try:
        claims: dict[str, str] = jwt.decode(
            authorization[7:],
            secret,
            algorithms=["HS256"],
            options={"require": ["exp", "sub", "tenant_id"]},
        )
    except jwt.PyJWTError as e:
        raise HTTPException(401, "invalid token") from e
    return claims


def get_ctx(authorization: Annotated[str | None, Header()] = None) -> Iterator[Ctx]:
    claims = _claims(authorization)
    with get_engine().begin() as conn:
        conn.execute(
            text("SELECT set_config('app.tenant_id', :t, true)"), {"t": claims["tenant_id"]}
        )
        # Role comes from the database (RLS-scoped), not the token, so revocation is immediate.
        role = conn.execute(
            text("SELECT role FROM membership WHERE user_id = :u"), {"u": claims["sub"]}
        ).scalar()
        if role is None:
            raise HTTPException(403, "not a member of this tenant")
        yield Ctx(claims["sub"], claims["tenant_id"], str(role), conn)


def require_admin(ctx: Annotated[Ctx, Depends(get_ctx)]) -> Ctx:
    if ctx.role != "admin":
        raise HTTPException(403, "admin only")
    return ctx


def require_uploader(ctx: Annotated[Ctx, Depends(get_ctx)]) -> Ctx:
    if ctx.role not in ("admin", "buyer"):
        raise HTTPException(403, "buyers and admins only")
    return ctx
