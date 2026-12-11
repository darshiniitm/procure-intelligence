"""v_spend_cube: spend lines joined to supplier, category tree, time buckets and source"""

from alembic import op

revision = "0007"
down_revision = "0006"


def upgrade() -> None:
    # security_invoker makes the view run with the caller's rights, so the RLS policies on the
    # underlying tables apply to whoever queries it (the view owner would bypass FORCE RLS rules
    # only if it ran as owner).
    op.execute(
        """
        CREATE VIEW v_spend_cube WITH (security_invoker = true) AS
        SELECT
            s.id AS line_id,
            s.tenant_id,
            s.spend_date,
            date_trunc('month', s.spend_date)::date AS month,
            extract(year FROM s.spend_date)::int AS year,
            extract(quarter FROM s.spend_date)::int AS quarter,
            s.supplier_id,
            coalesce(sp.display_name, s.supplier_raw, '(unknown)') AS supplier_name,
            s.category_id,
            c3.code AS l3_code, c3.name AS l3_name,
            c2.code AS l2_code, c2.name AS l2_name,
            c1.code AS l1_code, c1.name AS l1_name,
            s.item_key,
            s.item_description,
            s.quantity,
            s.unit,
            s.unit_price,
            s.currency,
            s.amount,
            s.amount_base,
            coalesce(nullif(s.cost_center, ''), '(none)') AS business_unit,
            s.source_file_id,
            f.filename,
            s.raw_line_id,
            r.row_ref
        FROM spend_line s
        JOIN source_file f ON f.id = s.source_file_id
        JOIN raw_line r ON r.id = s.raw_line_id
        LEFT JOIN supplier sp ON sp.id = s.supplier_id
        LEFT JOIN category c3 ON c3.id = s.category_id
        LEFT JOIN category c2 ON c2.id = c3.parent_id
        LEFT JOIN category c1 ON c1.id = c2.parent_id
        """
    )
    op.execute("GRANT SELECT ON v_spend_cube TO procure_app")


def downgrade() -> None:
    raise NotImplementedError("forward-only")
