from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, text

from core.db.session import get_engine


@contextmanager
def tenant_conn(tenant_id: str) -> Iterator[Connection]:
    """A transaction scoped to one tenant (RLS applies). Commits on success."""
    with get_engine().begin() as conn:
        conn.execute(text("SELECT set_config('app.tenant_id', :t, true)"), {"t": tenant_id})
        yield conn
