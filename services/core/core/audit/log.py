import json
from typing import Any

from sqlalchemy import Connection, text


def record(
    conn: Connection,
    *,
    actor_type: str,
    actor_id: str,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    """Append an audit event for the tenant bound to this connection (app.tenant_id)."""
    conn.execute(
        text(
            "INSERT INTO audit_event (tenant_id, actor_type, actor_id, action, target_type, "
            "target_id, detail_json) VALUES (current_setting('app.tenant_id')::uuid, :at, :ai, "
            ":a, :tt, :ti, CAST(:d AS jsonb))"
        ),
        {
            "at": actor_type,
            "ai": actor_id,
            "a": action,
            "tt": target_type,
            "ti": target_id,
            "d": json.dumps(detail or {}),
        },
    )
