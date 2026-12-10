from datetime import UTC, datetime

from sqlalchemy import text

from core.db.session import get_engine

_ENSURE = """
CREATE TABLE IF NOT EXISTS worker_heartbeat (
    worker_id text PRIMARY KEY,
    beat_at timestamptz NOT NULL
)
"""


def beat(worker_id: str) -> None:
    with get_engine().begin() as conn:
        conn.execute(text(_ENSURE))
        conn.execute(
            text(
                "INSERT INTO worker_heartbeat (worker_id, beat_at) VALUES (:w, :t) "
                "ON CONFLICT (worker_id) DO UPDATE SET beat_at = EXCLUDED.beat_at"
            ),
            {"w": worker_id, "t": datetime.now(UTC)},
        )


def latest_beat_age_s() -> float | None:
    with get_engine().connect() as conn:
        exists = conn.execute(text("SELECT to_regclass('worker_heartbeat')")).scalar()
        if exists is None:
            return None
        row = conn.execute(
            text("SELECT EXTRACT(EPOCH FROM (now() - max(beat_at))) FROM worker_heartbeat")
        ).scalar()
    return float(row) if row is not None else None
