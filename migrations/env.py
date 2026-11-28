"""Apply Alembic revisions in a serialized PostgreSQL transaction."""

import os

from alembic import context
from sqlalchemy import text

from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import metadata
from support_ai.settings import Settings

settings = Settings()
if context.is_offline_mode():
    raise RuntimeError("Run migrations with the dedicated PostgreSQL migration role.")
command = context.config.cmd_opts
if (
    command is not None
    and command.cmd[0].__name__ == "downgrade"
    and (
        settings.environment != "test"
        or os.environ.get("SUPPORT_ALLOW_TEST_DOWNGRADE") != settings.test_project
    )
):
    raise RuntimeError(
        "Downgrade requires an isolated test database and matching project identity."
    )

engine = sync_engine(settings)
try:
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(481353, 1)"))
        context.configure(connection=connection, target_metadata=metadata, transactional_ddl=True)
        with context.begin_transaction():
            context.run_migrations()
finally:
    engine.dispose()
