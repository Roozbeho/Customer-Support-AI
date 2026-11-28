"""PostgreSQL-owned outbox publisher with token-checked completion."""

import logging
import signal
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from random import uniform
from threading import Event
from uuid import UUID, uuid4

from sqlalchemy import Engine, func, or_, select, update
from sqlalchemy.exc import SQLAlchemyError

from support_ai.broker import PublishError, publish
from support_ai.events import StageEvent
from support_ai.logging import configure_logging, log_event
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import outbox_events
from support_ai.settings import Settings


@dataclass(frozen=True, slots=True)
class Publication:
    event: StageEvent
    queue: str
    token: UUID
    attempt: int


def claim(engine: Engine, *, limit: int = 1) -> list[Publication]:
    with engine.begin() as session:
        now = session.execute(select(func.clock_timestamp())).scalar_one()
        rows = session.execute(
            select(outbox_events)
            .where(
                outbox_events.c.confirmed_at.is_(None),
                outbox_events.c.available_at <= now,
                or_(outbox_events.c.claim_until.is_(None), outbox_events.c.claim_until <= now),
            )
            .order_by(outbox_events.c.available_at, outbox_events.c.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        ).all()
        claimed = []
        for row in rows:
            token = uuid4()
            attempt = row.published_attempts + 1
            session.execute(
                update(outbox_events)
                .where(outbox_events.c.id == row.id)
                .values(
                    claim_token=token,
                    claim_until=now + timedelta(seconds=15),
                    published_attempts=attempt,
                )
            )
            claimed.append(
                Publication(
                    StageEvent.model_validate(row.envelope),
                    row.queue,
                    token,
                    attempt,
                )
            )
        return claimed


def dispatch_one(
    engine: Engine,
    broker_url: str,
    *,
    send: Callable[[str, StageEvent, str], None] = publish,
) -> bool:
    pending = claim(engine)
    if not pending:
        return False
    item = pending[0]
    try:
        send(broker_url, item.event, item.queue)
    except PublishError:
        values = {
            "available_at": func.clock_timestamp()
            + timedelta(
                seconds=min(60, 2 ** min(item.attempt, 6) + uniform(0, 1)),
            ),
        }
        log_event("publication_failed", level=logging.WARNING, event_id=str(item.event.event_id))
    else:
        values = {"confirmed_at": func.clock_timestamp()}
    with engine.begin() as session:
        session.execute(
            update(outbox_events)
            .where(
                outbox_events.c.id == item.event.event_id,
                outbox_events.c.claim_token == item.token,
                outbox_events.c.claim_until > func.clock_timestamp(),
                outbox_events.c.confirmed_at.is_(None),
            )
            .values(**values, claim_token=None, claim_until=None)
        )
    return True


def main() -> None:
    config = Settings()
    configure_logging(config.log_level)
    engine = sync_engine(config)
    stopping = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopping.set())
    log_event("publisher_started")
    try:
        while not stopping.is_set():
            try:
                if not dispatch_one(engine, config.rabbitmq_url.get_secret_value()):
                    stopping.wait(0.25)
            except SQLAlchemyError:
                log_event("publisher_database_unavailable", level=logging.WARNING)
                stopping.wait(2)
    finally:
        engine.dispose()
        log_event("publisher_stopped")


if __name__ == "__main__":
    main()
