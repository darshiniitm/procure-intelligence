"""Keep the app role's password equal to APP_DB_PASSWORD on every deploy (run after migrations)."""

import os

import psycopg
from psycopg import sql

if __name__ == "__main__":
    url = os.environ["MIGRATION_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(
            sql.SQL("ALTER ROLE procure_app PASSWORD {}").format(
                sql.Literal(os.environ["APP_DB_PASSWORD"])
            )
        )
