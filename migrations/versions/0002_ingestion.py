"""Create call and storage registration tables."""

from alembic import op

from migrations.operations import downgrade_tables, upgrade_tables
from support_ai.persistence.schema_v1 import INGESTION

revision = "0002_ingestion"
down_revision = "0001_identity"


def upgrade() -> None:
    upgrade_tables(INGESTION, append_only=frozenset({"audio_object_history"}))
    op.execute("INSERT INTO capacity_slots (singleton) VALUES (true)")


def downgrade() -> None:
    downgrade_tables(INGESTION)
