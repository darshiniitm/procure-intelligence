import os

from alembic import context
from sqlalchemy import create_engine

url = os.environ.get("MIGRATION_DATABASE_URL") or os.environ["DATABASE_URL"]


def run() -> None:
    engine = create_engine(url)
    with engine.connect() as conn:
        context.configure(connection=conn, target_metadata=None)
        with context.begin_transaction():
            context.run_migrations()
        conn.commit()


run()
