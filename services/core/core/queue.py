"""Procrastinate app (Postgres-backed queue). Task bodies live in worker/tasks.py.

The API only *defers* jobs (sync connector, task looked up by name); the worker runs them
(async connector).
"""

from typing import Any

import procrastinate

from core.config import get_settings

QUEUE = "ingest"


def _conninfo() -> str:
    return get_settings().database_url.replace("postgresql+psycopg://", "postgresql://")


def make_app(role: str) -> procrastinate.App:
    connector: Any = (
        procrastinate.PsycopgConnector(conninfo=_conninfo())
        if role == "worker"
        else procrastinate.SyncPsycopgConnector(conninfo=_conninfo())
    )
    return procrastinate.App(connector=connector)


def defer(task_name: str, **kwargs: Any) -> None:
    """Enqueue a job from the API process. Call only after the DB transaction has committed."""
    app = make_app("api")
    with app.open():
        app.configure_task(name=task_name, queue=QUEUE).defer(**kwargs)
