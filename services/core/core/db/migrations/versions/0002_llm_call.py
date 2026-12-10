"""llm_call log (metadata only; no prompts or outputs are stored)"""

from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE llm_call (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            purpose text NOT NULL,
            model text NOT NULL,
            prompt_version text NOT NULL,
            input_tokens int NOT NULL DEFAULT 0,
            output_tokens int NOT NULL DEFAULT 0,
            latency_ms int NOT NULL DEFAULT 0,
            status text NOT NULL,
            request_hash text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX llm_call_tenant_created ON llm_call (tenant_id, created_at DESC);
        ALTER TABLE llm_call ENABLE ROW LEVEL SECURITY;
        ALTER TABLE llm_call FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON llm_call
            USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
        GRANT SELECT, INSERT ON llm_call TO procure_app;
        """
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only")
