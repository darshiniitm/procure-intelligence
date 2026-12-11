"""classification: user rules, cache, few-shot corrections"""

from alembic import op

revision = "0006"
down_revision = "0005"
TABLES = ["classification_rule", "classification_cache", "classification_example"]


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE classification_rule (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            supplier_id uuid REFERENCES supplier(id) ON DELETE CASCADE,
            description_contains text,
            category_id uuid NOT NULL REFERENCES category(id) ON DELETE CASCADE,
            created_by text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CHECK (supplier_id IS NOT NULL OR description_contains IS NOT NULL)
        );
        CREATE TABLE classification_cache (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            desc_normalized text NOT NULL,
            supplier_key text NOT NULL DEFAULT '',
            category_id uuid NOT NULL REFERENCES category(id) ON DELETE CASCADE,
            confidence numeric NOT NULL,
            source text NOT NULL CHECK (source IN ('llm', 'user')),
            model text,
            prompt_version text,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, desc_normalized, supplier_key)
        );
        CREATE TABLE classification_example (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            description text NOT NULL,
            supplier_name text,
            category_id uuid NOT NULL REFERENCES category(id) ON DELETE CASCADE,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX spend_line_item_key ON spend_line (item_key);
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
