from sqlalchemy import create_engine
from sqlalchemy.engine import URL, Engine, make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, sessionmaker

from support_ai.settings import Settings


def database_url(settings: Settings) -> URL:
    return make_url(settings.database_url.get_secret_value())


def sync_engine(settings: Settings) -> Engine:
    """Construct the engine inside the owning process, including prefork children."""
    return create_engine(
        database_url(settings),
        connect_args={
            "connect_timeout": 3,
            "options": f"-c timezone=UTC -c statement_timeout={settings.statement_timeout_ms}",
        },
        pool_pre_ping=True,
        pool_size=settings.pool_size,
        max_overflow=0,
        pool_timeout=3,
        hide_parameters=True,
    )


def async_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        database_url(settings),
        connect_args={
            "connect_timeout": 3,
            "options": f"-c timezone=UTC -c statement_timeout={settings.statement_timeout_ms}",
        },
        pool_pre_ping=True,
        pool_size=settings.pool_size,
        max_overflow=0,
        pool_timeout=3,
        hide_parameters=True,
    )


def sync_sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


def async_sessions(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
