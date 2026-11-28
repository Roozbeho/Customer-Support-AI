"""Create identity, catalog, and policy tables."""

from alembic import op

from migrations.operations import downgrade_tables, upgrade_tables
from support_ai.persistence.schema_v1 import IDENTITY

revision = "0001_identity"
down_revision = None


def upgrade() -> None:
    upgrade_tables(IDENTITY, append_only=frozenset({"audit_logs", "routing_policies"}))
    op.execute("GRANT SELECT ON TABLE alembic_version TO support_app")


def downgrade() -> None:
    downgrade_tables(IDENTITY)
