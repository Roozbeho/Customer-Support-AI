"""Declared RabbitMQ topology and confirmed Celery v2 publications."""

import json
import os
from urllib.parse import quote, unquote

import httpx
from kombu import Connection, Exchange, Producer  # type: ignore[import-untyped]
from sqlalchemy.engine import make_url

from support_ai.events import EXCHANGE, TASK_NAME, StageEvent
from support_ai.settings import Settings

WORK_QUEUES = ("audio", "text", "routing")
DEAD_LETTER_EXCHANGE = "support.quarantine"
DEAD_LETTER_QUEUE = "support.q.quarantine"


class PublishError(Exception):
    """A delivery could not be positively confirmed and routed."""


def publish(broker_url: str, event: StageEvent, routing_key: str) -> None:
    returned = False

    def on_return(*arguments: object) -> None:
        nonlocal returned
        returned = True

    identifier = str(event.event_id)
    headers = {
        "lang": "py",
        "task": TASK_NAME,
        "id": identifier,
        "root_id": str(event.job_id),
        "parent_id": (str(event.causation_id) if event.causation_id is not None else None),
        "argsrepr": "<reference>",
        "kwargsrepr": "{}",
        "retries": 0,
    }
    body = json.dumps(
        [
            [event.model_dump(mode="json")],
            {},
            {"callbacks": None, "errbacks": None, "chain": None, "chord": None},
        ]
    )
    try:
        with Connection(
            broker_url,
            connect_timeout=3,
            transport_options={"confirm_publish": True},
        ) as connection:
            connection.connect()
            exchange = Exchange(EXCHANGE, "direct", durable=True, no_declare=True)
            producer = Producer(
                connection, exchange=exchange, auto_declare=False, on_return=on_return
            )
            confirmed = producer.publish(
                body,
                content_type="application/json",
                content_encoding="utf-8",
                headers=headers,
                correlation_id=identifier,
                routing_key=routing_key,
                delivery_mode=2,
                mandatory=True,
                retry=False,
                timeout=5,
                confirm_timeout=5,
            )
            if returned or confirmed is False:
                raise PublishError("Broker returned or rejected publication.")
    except PublishError:
        raise
    except Exception:
        raise PublishError("Broker publication could not be confirmed.") from None


def bootstrap() -> None:
    """Run under the separate topology operator identity."""
    settings = Settings()
    url = make_url(settings.rabbitmq_url.get_secret_value())
    if url.username is None or url.password is None or url.database is None:
        raise RuntimeError("Topology operator configuration is incomplete.")
    vhost = quote(unquote(url.database), safe="")
    prefix = "/api"
    exchange = {"type": "direct", "durable": True, "auto_delete": False}
    queue = {"durable": True, "auto_delete": False, "arguments": {"x-queue-type": "quorum"}}
    with httpx.Client(
        base_url="http://rabbitmq:15672",
        auth=(url.username, url.password),
        timeout=8,
        trust_env=False,
    ) as client:

        def put(path: str, body: dict[str, object]) -> None:
            client.put(prefix + path, json=body).raise_for_status()

        for name in (EXCHANGE, DEAD_LETTER_EXCHANGE):
            put(f"/exchanges/{vhost}/{name}", exchange)
        put(f"/queues/{vhost}/{DEAD_LETTER_QUEUE}", queue)
        put(
            f"/policies/{vhost}/support-work-safety",
            {
                "pattern": r"^support\.q\.(audio|text|routing)$",
                "apply-to": "quorum_queues",
                "priority": 10,
                "definition": {
                    "dead-letter-exchange": DEAD_LETTER_EXCHANGE,
                    "dead-letter-routing-key": "quarantine",
                    "dead-letter-strategy": "at-least-once",
                    "delivery-limit": 6,
                    "overflow": "reject-publish",
                    "max-length": 1000,
                },
            },
        )
        for key, exchanger in [
            *((item, EXCHANGE) for item in WORK_QUEUES),
            ("quarantine", DEAD_LETTER_EXCHANGE),
        ]:
            name = f"support.q.{key}"
            put(f"/queues/{vhost}/{name}", queue)
            path = f"{prefix}/bindings/{vhost}/e/{exchanger}/q/{name}"
            client.post(path, json={"routing_key": key, "arguments": {}}).raise_for_status()
            current = client.get(path)
            current.raise_for_status()
            bindings = current.json()
            if len(bindings) != 1 or bindings[0]["routing_key"] != key:
                raise RuntimeError("Broker binding differs from the declared topology.")
        publisher_secret = os.environ["SUPPORT_PUBLISH_SECRET"]
        put("/users/support_publish", {"password": publisher_secret, "tags": ""})
        put(
            f"/permissions/{vhost}/support_publish",
            {
                "configure": "^$",
                "write": r"^support\.jobs$",
                "read": "^$",
            },
        )
        consumer_secret = os.environ["SUPPORT_CONSUME_SECRET"]
        put("/users/support_consume", {"password": consumer_secret, "tags": ""})
        put(
            f"/permissions/{vhost}/support_consume",
            {
                "configure": "^$",
                "write": "^$",
                "read": r"^support\.q\.(audio|text|routing)$",
            },
        )
    print("RabbitMQ quorum queues, routing and restricted publisher verified.")


if __name__ == "__main__":
    bootstrap()
