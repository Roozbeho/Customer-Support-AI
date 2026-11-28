"""Initial revision DDL and application role grants."""

from collections.abc import Sequence

from alembic import op
from sqlalchemy import Table
from sqlalchemy.schema import CreateIndex, CreateTable, DropTable


def upgrade_tables(tables: Sequence[Table], *, append_only: frozenset[str] = frozenset()) -> None:
    for table in tables:
        op.execute(CreateTable(table))
        for index in sorted(table.indexes, key=lambda item: item.name or ""):
            op.execute(CreateIndex(index))
        privileges = (
            "SELECT, INSERT" if table.name in append_only else "SELECT, INSERT, UPDATE, DELETE"
        )
        op.execute(f"GRANT {privileges} ON TABLE {table.name} TO support_app")


def downgrade_tables(tables: Sequence[Table]) -> None:
    for table in reversed(tables):
        op.execute(DropTable(table))
