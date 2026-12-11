"""supplier normalization: aliases with embeddings, cleaned name on spend lines"""

from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE supplier_alias (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            supplier_id uuid NOT NULL REFERENCES supplier(id) ON DELETE CASCADE,
            alias_clean text NOT NULL,
            example_raw text NOT NULL,
            source text NOT NULL CHECK (source IN ('exact', 'embedding', 'llm', 'user')),
            similarity numeric,
            reason text,
            embedding vector(768),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, alias_clean)
        );
        CREATE INDEX supplier_alias_supplier ON supplier_alias (supplier_id);
        CREATE INDEX supplier_alias_embedding ON supplier_alias
            USING hnsw (embedding vector_cosine_ops);
        ALTER TABLE spend_line ADD COLUMN supplier_clean text;
        CREATE INDEX spend_line_supplier ON spend_line (supplier_id);
        ALTER TABLE supplier_alias ENABLE ROW LEVEL SECURITY;
        ALTER TABLE supplier_alias FORCE ROW LEVEL SECURITY;
        CREATE POLICY tenant_isolation ON supplier_alias
            USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
        GRANT SELECT, INSERT, UPDATE, DELETE ON supplier_alias TO procure_app;
        """
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only")
