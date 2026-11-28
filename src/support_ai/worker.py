"""Prefork Celery workers for the versioned stage transport."""

import argparse
import logging
import os
from pathlib import Path
from threading import Event, Thread
from time import sleep
from typing import Any

from billiard.exceptions import SoftTimeLimitExceeded  # type: ignore[import-untyped]
from celery import Celery, signals  # type: ignore[import-untyped]
from celery.exceptions import Reject  # type: ignore[import-untyped]
from celery.worker.consumer import Consumer  # type: ignore[import-untyped]
from kombu import Exchange, Queue  # type: ignore[import-untyped]
from pydantic import ValidationError
from sqlalchemy import Engine, select
from sqlalchemy.exc import SQLAlchemyError

from support_ai.broker import WORK_QUEUES
from support_ai.events import EXCHANGE, TASK_NAME, StageEvent
from support_ai.logging import configure_logging, log_event
from support_ai.persistence.database import sync_engine
from support_ai.persistence.schema_v1 import calls, processed_events
from support_ai.persistence.storage import S3Storage, StorageError
from support_ai.pipeline import persist, run_stage
from support_ai.real_pipeline import Runtime
from support_ai.settings import Settings
from support_ai.workflow import (
    InvalidEvent,
    Lease,
    StageError,
    claim_stage,
    finish,
    renew,
)

config = Settings()
app = Celery("support_ai", broker=config.rabbitmq_url.get_secret_value())
app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_backend=None,
    task_ignore_result=True,
    task_acks_late=True,
    task_acks_on_failure_or_timeout=False,
    task_reject_on_worker_lost=True,
    task_soft_time_limit=30 if config.mock_providers else 160,
    task_time_limit=45 if config.mock_providers else 175,
    task_create_missing_queues=False,
    worker_prefetch_multiplier=1,
    worker_detect_quorum_queues=True,
    worker_enable_remote_control=False,
    worker_send_task_events=False,
    worker_hijack_root_logger=False,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"confirm_publish": True},
    task_queues=tuple(
        Queue(
            f"support.q.{key}",
            Exchange(EXCHANGE, "direct", no_declare=True),
            routing_key=key,
            queue_arguments={"x-queue-type": "quorum"},
            no_declare=True,
        )
        for key in WORK_QUEUES
    ),
)
_process_engine: Engine | None = None
_process_storage: S3Storage | None = None
_process_runtime: Runtime | None = None


def setup_logs(**options: Any) -> None:
    configure_logging(config.log_level)
    logging.getLogger().handlers = [logging.NullHandler()]
    logging.getLogger("celery").handlers = [logging.NullHandler()]
    logging.getLogger("celery").propagate = False


def initialize_child(**options: Any) -> None:
    global _process_engine, _process_storage, _process_runtime
    _process_engine = sync_engine(config)
    if not config.mock_providers:
        _process_runtime = Runtime(config)
    path = config.s3_reader_secret_file
    if path is not None:
        _process_storage = S3Storage.from_file(
            config.s3_endpoint_url,
            config.s3_region,
            "reader",
            Path(path),
        )
    log_event("worker_process_ready")


def dispose_child(**options: Any) -> None:
    if _process_engine is not None:
        _process_engine.dispose()
    if _process_storage is not None:
        _process_storage.close()
    if _process_runtime is not None:
        _process_runtime.close()
    log_event("worker_process_stopped")


signals.setup_logging.connect(setup_logs)
signals.worker_process_init.connect(initialize_child)
signals.worker_process_shutdown.connect(dispose_child)


class SafeConsumer(Consumer):  # type: ignore[misc]
    def _quarantine(self, message: Any, label: str) -> None:
        log_event("delivery_rejected", level=logging.WARNING, reason=label)
        message.reject_log_error(logging.getLogger("celery"), self.connection_errors)

    def on_decode_error(self, message: Any, exc: Exception) -> None:
        self._quarantine(message, "decode_error")

    def on_unknown_task(self, body: Any, message: Any, exc: Exception) -> None:
        self._quarantine(message, "unknown_task")

    def on_invalid_task(self, body: Any, message: Any, exc: Exception) -> None:
        self._quarantine(message, "invalid_task")

    def on_unknown_message(self, body: Any, message: Any) -> None:
        self._quarantine(message, "unknown_message")


def _controlled_fault(engine: Engine, lease: Lease) -> str | None:
    if not config.test_faults or lease.event.generation != 1 or lease.name != "validate_audio":
        return None
    with engine.connect() as db:
        scenario = db.scalar(select(calls.c.scenario).where(calls.c.id == lease.event.call_id))
    if scenario in {"m08_crash", "m08_soft", "m08_hard", "m08_retry", "m08_ack_loss"}:
        log_event("worker_fault_ready", pid=os.getpid(), job_id=str(lease.event.job_id))
        if scenario == "m08_retry":
            raise StageError("fixture_failure", retryable=False)
        if scenario in ("m08_crash", "m08_soft", "m08_hard"):
            try:
                sleep(40)
            except SoftTimeLimitExceeded:
                if scenario != "m08_hard":
                    raise
                sleep(60)
        fault: str = scenario
        return fault
    return None


def task(self: Any, event: object) -> None:
    engine = _process_engine
    storage = _process_storage
    if engine is None:
        raise Reject("worker_not_initialized", requeue=False)
    try:
        parsed = StageEvent.model_validate(event)
        route = self.request.delivery_info["routing_key"]
        if self.request.id != str(parsed.event_id):
            raise InvalidEvent()
        lease = claim_stage(engine, parsed, route)
    except (ValidationError, InvalidEvent, KeyError):
        log_event("delivery_rejected", level=logging.WARNING, reason="invalid_reference")
        raise Reject("invalid_reference", requeue=False) from None
    except SQLAlchemyError:
        log_event("delivery_rejected", level=logging.WARNING, reason="database_unavailable")
        raise Reject("database_unavailable", requeue=False) from None
    if lease is None:
        return
    stopping = Event()
    authority_lost = Event()

    def heartbeat() -> None:
        while not stopping.wait(10):
            try:
                if not renew(engine, lease):
                    authority_lost.set()
                    return
            except SQLAlchemyError:
                authority_lost.set()
                log_event("heartbeat_database_unavailable", level=logging.WARNING)
                return

    thread = Thread(target=heartbeat, daemon=True)
    thread.start()
    result: dict[str, object] | StageError
    fault = None
    try:
        fault = _controlled_fault(engine, lease)
        result = run_stage(
            engine,
            storage,
            lease,
            test_faults=config.test_faults,
            runtime=_process_runtime,
            cancelled=authority_lost.is_set,
        )
    except StorageError as error:
        result = StageError(
            f"storage_{error.code}",
            retryable=error.code in ("unavailable", "denied"),
        )
    except SoftTimeLimitExceeded:
        result = StageError("soft_timeout", retryable=True)
    except StageError as error:
        result = error
    except SQLAlchemyError:
        raise Reject("database_unavailable", requeue=False) from None
    finally:
        stopping.set()
        thread.join(timeout=7)
    try:
        outcome = finish(engine, lease, result, project=persist)
    except SQLAlchemyError:
        try:
            with engine.connect() as db:
                committed = db.scalar(
                    select(processed_events.c.event_id).where(
                        processed_events.c.event_id == parsed.event_id
                    )
                )
        except SQLAlchemyError:
            committed = None
        if committed is not None:
            log_event("stage_commit_recovered", event_id=str(parsed.event_id))
            return
        raise Reject("database_unavailable", requeue=False) from None
    if fault == "m08_ack_loss" and outcome == "succeeded":
        os._exit(19)
    log_event(
        f"stage_{outcome}",
        stage=lease.name,
        event_id=str(parsed.event_id),
        job_id=str(parsed.job_id),
        correlation_id=parsed.correlation_id,
    )


app.task(name=TASK_NAME, bind=True)(task)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--queue", required=True, choices=WORK_QUEUES)
    parser.add_argument("--concurrency", type=int, choices=(1, 2, 3, 4), required=True)
    options = parser.parse_args()
    worker = app.Worker(
        pool="prefork",
        queues=[f"support.q.{options.queue}"],
        concurrency=options.concurrency,
        loglevel=config.log_level,
        consumer_cls=SafeConsumer,
        without_heartbeat=True,
        without_mingle=True,
        without_gossip=True,
        hostname=f"{options.queue}@%h",
    )
    worker.start()


if __name__ == "__main__":
    main()
