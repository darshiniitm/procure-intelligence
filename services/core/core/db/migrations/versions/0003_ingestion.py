"""ingestion: files, jobs, mappings, raw/spend lines, suppliers, categories, review, fx, queue"""

from alembic import op

revision = "0003"
down_revision = "0002"

TENANT_TABLES = [
    "source_file",
    "ingest_job",
    "column_mapping",
    "raw_line",
    "supplier",
    "category",
    "spend_line",
    "review_item",
]


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE source_file (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            filename text NOT NULL,
            mime text NOT NULL,
            kind text NOT NULL CHECK (kind IN ('csv', 'xlsx', 'pdf')),
            sha256 text NOT NULL,
            size_bytes bigint NOT NULL,
            storage_key text NOT NULL,
            status text NOT NULL DEFAULT 'uploaded' CHECK (status IN
                ('uploaded', 'analyzing', 'awaiting_mapping', 'queued', 'processing',
                 'done', 'needs_review', 'failed')),
            uploaded_by text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, sha256)
        );
        CREATE TABLE ingest_job (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            source_file_id uuid NOT NULL REFERENCES source_file(id),
            kind text NOT NULL CHECK (kind IN ('analyze', 'import')),
            status text NOT NULL DEFAULT 'queued'
                CHECK (status IN ('queued', 'running', 'succeeded', 'failed')),
            error text,
            stats_json jsonb NOT NULL DEFAULT '{}',
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE column_mapping (
            source_file_id uuid PRIMARY KEY REFERENCES source_file(id),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            mapping_json jsonb NOT NULL,
            proposed_by text NOT NULL DEFAULT 'rules',
            confirmed_by text,
            confirmed_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE raw_line (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            source_file_id uuid NOT NULL REFERENCES source_file(id),
            row_ref text NOT NULL,
            payload_json jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX raw_line_file ON raw_line (source_file_id);
        CREATE TABLE supplier (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            display_name text NOT NULL,
            country text,
            website text,
            parent_name text,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE TABLE category (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            code text NOT NULL,
            name text NOT NULL,
            level int NOT NULL,
            parent_id uuid REFERENCES category(id),
            created_at timestamptz NOT NULL DEFAULT now(),
            UNIQUE (tenant_id, code)
        );
        CREATE TABLE spend_line (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            raw_line_id uuid NOT NULL REFERENCES raw_line(id),
            source_file_id uuid NOT NULL REFERENCES source_file(id),
            supplier_raw text,
            supplier_id uuid REFERENCES supplier(id),
            category_id uuid REFERENCES category(id),
            item_description text,
            item_key text,
            quantity numeric,
            unit text,
            unit_price numeric,
            amount numeric NOT NULL,
            currency text NOT NULL,
            amount_base numeric NOT NULL,
            spend_date date,
            gl_code text,
            cost_center text,
            po_number text,
            invoice_number text,
            class_confidence numeric,
            class_source text CHECK (class_source IN ('cache', 'llm', 'rule', 'user')),
            extract_confidence numeric,
            created_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX spend_line_file ON spend_line (source_file_id);
        CREATE TABLE review_item (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id uuid NOT NULL REFERENCES tenant(id),
            kind text NOT NULL CHECK (kind IN
                ('mapping', 'supplier_merge', 'classification', 'extraction')),
            ref_id uuid,
            payload_json jsonb NOT NULL DEFAULT '{}',
            status text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
            resolved_by text,
            created_at timestamptz NOT NULL DEFAULT now()
        );

        -- Static rates (units of USD per 1 unit of currency). Global reference data.
        CREATE TABLE fx_rate (
            currency text PRIMARY KEY,
            usd_per_unit numeric NOT NULL CHECK (usd_per_unit > 0)
        );
        INSERT INTO fx_rate VALUES ('USD', 1), ('EUR', 1.08), ('GBP', 1.27), ('INR', 0.012),
            ('CAD', 0.73), ('AUD', 0.65), ('JPY', 0.0067), ('CNY', 0.14), ('SGD', 0.74),
            ('AED', 0.2723);
        """
    )
    for t in TENANT_TABLES:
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
    op.execute("GRANT SELECT ON fx_rate TO procure_app")

    # Procrastinate (Postgres-backed job queue) schema.
    from procrastinate.schema import SchemaManager

    op.execute(SchemaManager.get_schema())
    op.execute(
        """
        DO $$ DECLARE r record; BEGIN
          FOR r IN SELECT tablename FROM pg_tables
                   WHERE schemaname = 'public' AND tablename LIKE 'procrastinate\\_%' LOOP
            EXECUTE format('GRANT ALL ON %I TO procure_app', r.tablename);
          END LOOP;
          FOR r IN SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                   WHERE n.nspname = 'public' AND c.relkind = 'S'
                     AND c.relname LIKE 'procrastinate\\_%' LOOP
            EXECUTE format('GRANT ALL ON SEQUENCE %I TO procure_app', r.relname);
          END LOOP;
          FOR r IN SELECT p.oid::regprocedure AS sig FROM pg_proc p
                   JOIN pg_namespace n ON n.oid = p.pronamespace
                   WHERE n.nspname = 'public' AND p.proname LIKE 'procrastinate\\_%' LOOP
            EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO procure_app', r.sig);
          END LOOP;
        END $$;
        """
    )


def downgrade() -> None:
    raise NotImplementedError("forward-only")
