import json
import logging
from datetime import UTC, datetime

logger = logging.getLogger("support_ai")


def log_event(event: str, *, level: int = logging.INFO, **fields: str | int | float) -> None:
    logger.log(level, event, extra={"event": json.dumps(fields)})


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields = json.loads(getattr(record, "event", "{}"))
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(),
                "level": record.levelname,
                "event": record.msg,
                **fields,
            }
        )


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logger.handlers = [handler]
    logger.setLevel(level)
    logger.propagate = False
