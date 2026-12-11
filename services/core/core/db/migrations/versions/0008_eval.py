"""eval: runs, per-case results, and human ratings"""

from alembic import op

revision = "0008"
down_revision = "0007"
TABLES = ["eval_run", "eval_result", "eval_rating"]


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE eval_run (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            family text NOT NULL,
            label text NOT NULL,
            meta_json jsonb NOT NULL DEFAULT '{}',
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE eval_result (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            run_id uuid NOT NULL REFERENCES eval_run(id) ON DELETE CASCADE,
            case_id text NOT NULL,
            family text NOT NULL,
            coordinates jsonb NOT NULL,
            request_json jsonb NOT NULL,
            golden_json jsonb NOT NULL,
            actual_json jsonb,
            auto_diff jsonb NOT NULL DEFAULT '[]',
            auto_pass boolean,
            error text,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (run_id, case_id)
        );
        CREATE TABLE eval_rating (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            result_id uuid NOT NULL REFERENCES eval_result(id) ON DELETE CASCADE,
            rater text NOT NULL,
            score smallint NOT NULL CHECK (score BETWEEN 0 AND 5),
            verdict text NOT NULL CHECK (verdict IN ('pass', 'partial', 'fail')),
            tags text[] NOT NULL DEFAULT '{}',
            note text NOT NULL DEFAULT '',
            rated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (result_id, rater)
        );
        """
    )
    for t in TABLES:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation ON {t}
            USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            """
        )
        op.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE ON {t} TO procure_app")


def downgrade() -> None:
    raise NotImplementedError("forward-only")
