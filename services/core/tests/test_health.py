from fastapi.testclient import TestClient

from api.main import app


def test_health_reports_db_down_without_database(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://x:x@127.0.0.1:1/x")
    from core.config import get_settings
    from core.db import session

    get_settings.cache_clear()
    session._engine = None
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert r.json()["db"] == "down"
