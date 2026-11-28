"""Create the complaint evidence, ticket, and review tables."""

from alembic import op
from sqlalchemy.schema import CreateSequence, DropSequence

from migrations.operations import downgrade_tables, upgrade_tables
from support_ai.persistence.schema_v1 import TICKETING, ticket_number

revision = "0004_ticketing"
down_revision = "0003_workflow"


def upgrade() -> None:
    op.execute(CreateSequence(ticket_number))
    op.execute("GRANT USAGE ON SEQUENCE ticket_number TO support_app")
    upgrade_tables(
        TICKETING,
        append_only=frozenset(
            {
                "complaint_revisions",
                "complaint_evidence",
                "ticket_status_history",
                "review_actions",
                "notifications",
            }
        ),
    )


def downgrade() -> None:
    downgrade_tables(TICKETING)
    op.execute(DropSequence(ticket_number))
