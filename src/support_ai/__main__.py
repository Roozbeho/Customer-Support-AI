import argparse
import logging

import uvicorn
from pydantic import ValidationError
from pydantic_settings import SettingsError

from support_ai.api import create_app
from support_ai.logging import configure_logging, log_event
from support_ai.settings import Settings


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    try:
        settings = Settings()
    except (SettingsError, ValidationError):
        configure_logging("ERROR")
        log_event("invalid_configuration", level=logging.ERROR)
        raise SystemExit(2) from None
    configure_logging(settings.log_level)
    uvicorn.run(
        create_app(settings),
        host=args.host,
        port=args.port,
        access_log=False,
        proxy_headers=False,
        log_level="critical",
    )


if __name__ == "__main__":
    main()
