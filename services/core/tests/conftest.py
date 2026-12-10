import os
import uuid
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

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
