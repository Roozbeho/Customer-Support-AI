"""Singleton sweeps for expired work and private recording attempts."""

import logging
import signal
from pathlib import Path
from threading import Event

from sqlalchemy.exc import SQLAlchemyError

from support_ai.logging import configure_logging, log_event
from support_ai.persistence.database import sync_engine
from support_ai.persistence.storage import S3Storage
from support_ai.pipeline import resume_validated
from support_ai.settings import Settings
from support_ai.storage_ops import reconcile_attempts
from support_ai.workflow import reconcile_work


def main() -> None:
    config = Settings()
    configure_logging(config.log_level)
    stopping = Event()
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda *_: stopping.set())
    engine = sync_engine(config)
    storage = None
    if config.s3_maintenance_secret_file is not None:
        storage = S3Storage.from_file(
            config.s3_endpoint_url,
            config.s3_region,
            "maintenance",
            Path(config.s3_maintenance_secret_file),
        )
    log_event("maintenance_started")
    try:
        while not stopping.is_set():
            try:
                recovered, rearmed = reconcile_work(engine)
                recovered += resume_validated(engine)
                cleaned = reconcile_attempts(engine, storage) if storage is not None else 0
                if recovered or rearmed or cleaned:
                    log_event(
                        "maintenance_sweep", recovered=recovered, rearmed=rearmed, cleaned=cleaned
                    )
            except SQLAlchemyError:
                log_event("maintenance_database_unavailable", level=logging.WARNING)
            stopping.wait(1)
    finally:
        if storage is not None:
            storage.close()
        engine.dispose()
        log_event("maintenance_stopped")


if __name__ == "__main__":
    main()
