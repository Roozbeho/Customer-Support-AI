"""Create processing, transmission, and provenance tables."""

from migrations.operations import downgrade_tables, upgrade_tables
from support_ai.persistence.schema_v1 import WORKFLOW

revision = "0003_workflow"
down_revision = "0002_ingestion"


def upgrade() -> None:
    upgrade_tables(
        WORKFLOW,
        append_only=frozenset(
            {
                "processed_events",
                "processing_artifacts",
                "transcripts",
                "transcript_segments",
                "model_predictions",
            }
        ),
    )


def downgrade() -> None:
    downgrade_tables(WORKFLOW)
