import pytest
from fastapi.testclient import TestClient

from api.main import app


def test_health_reports_db_down_without_database(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.config import get_settings
    from core.db import session

    with monkeypatch.context() as m:
        m.setenv("DATABASE_URL", "postgresql+psycopg://x:x@127.0.0.1:1/x")
        get_settings.cache_clear()
        session._engine = None
        try:
            r = TestClient(app).get("/health")
        finally:
            # Do not leak the unreachable engine or cached settings into later tests.
            get_settings.cache_clear()
            session._engine = None
    assert r.status_code == 503
    assert r.json()["db"] == "down"
