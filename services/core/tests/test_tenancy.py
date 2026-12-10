import os
from collections.abc import Iterator

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError

SECRET = "test-secret-test-secret-test-secret"


@pytest.fixture(scope="module")
def tenants(owner_engine: Engine, app_url: str) -> Iterator[dict[str, dict[str, str]]]:
    """Two tenants, each with an admin created via the real signup function."""
    app = create_engine(app_url)
    out: dict[str, dict[str, str]] = {}
    with app.begin() as c:
        for key in ("a", "b"):
            uid = f"user-{key}"
            c.execute(
                text('INSERT INTO "user" (id, name, email) VALUES (:i, :n, :e)'),
                {"i": uid, "n": key, "e": f"{key}@example.com"},
            )
            tid, role = c.execute(
                text("SELECT * FROM claim_signup(:i, :e, :n)"),
                {"i": uid, "e": f"{key}@example.com", "n": key},
            ).one()
            out[key] = {"user_id": uid, "tenant_id": str(tid), "role": role}
    os.environ["DATABASE_URL"] = app_url
    os.environ["AUTH_JWT_SECRET"] = SECRET
    from core.config import get_settings
    from core.db import session

    get_settings.cache_clear()
    session._engine = None
    yield out
    app.dispose()


def _scoped(app_url: str, tenant_id: str | None) -> tuple[object, ...]:
    eng = create_engine(app_url)
    conn = eng.connect()
    tx = conn.begin()
    if tenant_id:
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant_id})
    return eng, conn, tx


def test_tenant_a_cannot_read_tenant_b(tenants: dict[str, dict[str, str]], app_url: str) -> None:
    eng, conn, tx = _scoped(app_url, tenants["a"]["tenant_id"])  # type: ignore[misc]
    for table in ("membership", "audit_event", "invitation"):
        rows = conn.execute(text(f"SELECT tenant_id FROM {table}")).all()  # type: ignore[attr-defined]
        assert all(str(r[0]) == tenants["a"]["tenant_id"] for r in rows), table
    assert conn.execute(text("SELECT count(*) FROM membership")).scalar() == 1  # type: ignore[attr-defined]
    tx.rollback()  # type: ignore[attr-defined]
    eng.dispose()  # type: ignore[attr-defined]


def test_no_tenant_context_sees_nothing(tenants: dict[str, dict[str, str]], app_url: str) -> None:
    eng, conn, tx = _scoped(app_url, None)  # type: ignore[misc]
    for table in ("membership", "audit_event", "invitation"):
        assert conn.execute(text(f"SELECT count(*) FROM {table}")).scalar() == 0  # type: ignore[attr-defined]
    tx.rollback()  # type: ignore[attr-defined]
    eng.dispose()  # type: ignore[attr-defined]


def test_cannot_write_into_other_tenant(tenants: dict[str, dict[str, str]], app_url: str) -> None:
    eng, conn, tx = _scoped(app_url, tenants["a"]["tenant_id"])  # type: ignore[misc]
    with pytest.raises(DBAPIError):
        conn.execute(  # type: ignore[attr-defined]
            text(
                "INSERT INTO invitation (tenant_id, email, role) VALUES (:t, 'x@y.com', 'viewer')"
            ),
            {"t": tenants["b"]["tenant_id"]},
        )
    tx.rollback()  # type: ignore[attr-defined]
    eng.dispose()  # type: ignore[attr-defined]


def test_audit_is_append_only(tenants: dict[str, dict[str, str]], app_url: str) -> None:
    eng, conn, tx = _scoped(app_url, tenants["a"]["tenant_id"])  # type: ignore[misc]
    with pytest.raises(DBAPIError):
        conn.execute(text("DELETE FROM audit_event"))  # type: ignore[attr-defined]
    tx.rollback()  # type: ignore[attr-defined]
    eng.dispose()  # type: ignore[attr-defined]


def _token(t: dict[str, str], tenant_id: str | None = None) -> dict[str, str]:
    tok = jwt.encode(
        {"sub": t["user_id"], "tenant_id": tenant_id or t["tenant_id"], "exp": 4102444800},
        SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {tok}"}


def test_api_me_and_token_checks(tenants: dict[str, dict[str, str]]) -> None:
    from api.main import app

    c = TestClient(app)
    assert c.get("/me").status_code == 401
    assert c.get("/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    r = c.get("/me", headers=_token(tenants["a"]))
    assert r.status_code == 200 and r.json()["role"] == "admin"
    # user A presenting tenant B's id is not a member there
    assert c.get("/me", headers=_token(tenants["a"], tenants["b"]["tenant_id"])).status_code == 403


def test_invite_flow_and_audit(tenants: dict[str, dict[str, str]], owner_engine: Engine) -> None:
    from api.main import app

    c = TestClient(app)
    h = _token(tenants["a"])
    r = c.post("/invites", json={"email": "Buyer@Example.com", "role": "buyer"}, headers=h)
    assert r.status_code == 201
    assert (
        c.post(
            "/invites", json={"email": "buyer@example.com", "role": "viewer"}, headers=h
        ).status_code
        == 409
    )
    # invited person signs up: joins tenant A with the invited role instead of a new tenant
    with owner_engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO \"user\" (id, name, email) VALUES ('user-inv', 'inv', 'buyer@example.com')"
            )
        )
        tid, role = conn.execute(
            text("SELECT * FROM claim_signup('user-inv', 'buyer@example.com', 'inv')")
        ).one()
    assert str(tid) == tenants["a"]["tenant_id"] and role == "buyer"
    assert len(c.get("/members", headers=h).json()) == 2
    # a non-admin cannot invite
    inv = {"user_id": "user-inv", "tenant_id": tenants["a"]["tenant_id"], "role": "buyer"}
    assert (
        c.post(
            "/invites", json={"email": "z@example.com", "role": "viewer"}, headers=_token(inv)
        ).status_code
        == 403
    )
    actions = {e["action"] for e in c.get("/audit", headers=h).json()}
    assert {"tenant.created", "invite.created", "invite.accepted"} <= actions
    # tenant B's audit log shows none of it
    b_actions = {e["action"] for e in c.get("/audit", headers=_token(tenants["b"])).json()}
    assert b_actions == {"tenant.created"}
