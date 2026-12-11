"""supplier_alias: drop the HNSW index

An approximate index returns its top-k across ALL tenants and row-level security filters after,
so a tenant could miss its true nearest neighbour. Supplier lists per tenant are small enough for
an exact scan, which is also deterministic.
"""

from alembic import op

revision = "0005"
down_revision = "0004"


def upgrade() -> None:
    op.execute("DROP INDEX IF EXISTS supplier_alias_embedding")
    op.execute("CREATE INDEX IF NOT EXISTS supplier_alias_tenant ON supplier_alias (tenant_id)")


def downgrade() -> None:
    raise NotImplementedError("forward-only")
