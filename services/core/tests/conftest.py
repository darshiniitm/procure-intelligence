import os
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from tests.helpers import SECRET

OWNER_BASE = os.environ.get(
    "TEST_OWNER_URL", "postgresql+psycopg://procure:change-me@localhost:5432"
)
APP_PW = "test-app-pw"


def _db_available() -> bool:
    try:
        with create_engine(f"{OWNER_BASE}/postgres").connect() as c:
            c.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Engine]:
    if not _db_available():
        pytest.skip("no Postgres available (set TEST_OWNER_URL)")
    name = f"procure_test_{uuid.uuid4().hex[:8]}"
    admin = create_engine(f"{OWNER_BASE}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    os.environ["MIGRATION_DATABASE_URL"] = f"{OWNER_BASE}/{name}"
    os.environ["APP_DB_PASSWORD"] = APP_PW
    command.upgrade(Config("alembic.ini"), "head")
    eng = create_engine(f"{OWNER_BASE}/{name}")
    yield eng
    eng.dispose()
    with admin.connect() as c:
        c.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))


@pytest.fixture(scope="session")
def app_url(owner_engine: Engine) -> str:
    host = OWNER_BASE.split("@", 1)[1]
    return f"postgresql+psycopg://procure_app:{APP_PW}@{host}/{owner_engine.url.database}"


@pytest.fixture(scope="session")
def env(owner_engine: Engine, app_url: str, tmp_path_factory: pytest.TempPathFactory) -> Any:
    """Two ingest tenants (admins) plus a viewer in tenant A; app env pointed at the test DB."""
    app = create_engine(app_url)
    people: dict[str, dict[str, str]] = {}
    with app.begin() as c:
        for key in ("ingest_a", "ingest_b"):
            uid = f"user-{key}"
            c.execute(
                text('INSERT INTO "user" (id, name, email) VALUES (:i, :n, :e)'),
                {"i": uid, "n": key, "e": f"{key}@example.com"},
            )
            tid, role = c.execute(
                text("SELECT * FROM claim_signup(:i, :e, :n)"),
                {"i": uid, "e": f"{key}@example.com", "n": key},
            ).one()
            people[key] = {"user_id": uid, "tenant_id": str(tid), "role": role}
    with owner_engine.begin() as c:
        c.execute(text("INSERT INTO \"user\" (id, name, email) VALUES ('v1', 'v', 'v@x.com')"))
        c.execute(
            text("INSERT INTO membership (tenant_id, user_id, role) VALUES (:t, 'v1', 'viewer')"),
            {"t": people["ingest_a"]["tenant_id"]},
        )
    people["viewer"] = {**people["ingest_a"], "user_id": "v1", "role": "viewer"}
    os.environ.update(
        DATABASE_URL=app_url,
        AUTH_JWT_SECRET=SECRET,
        STORAGE_ROOT=str(tmp_path_factory.mktemp("files")),
        BASE_CURRENCY="USD",
    )
    from core.config import get_settings
    from core.db import session

    get_settings.cache_clear()
    session._engine = None
    yield people
    app.dispose()
