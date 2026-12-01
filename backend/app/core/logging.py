"""Application logging (S1)."""

import logging

from app.core.config import get_settings

_CONFIGURED = False


def configure_logging() -> None:
    """Send structured logs to the console. DEBUG in dev, INFO in prod."""
    global _CONFIGURED
    if _CONFIGURED:
        return

    settings = get_settings()
    level = logging.DEBUG if settings.ENV == "dev" else logging.INFO
    # One JSON-ish line per event so logs are easy to grep later.
    logging.basicConfig(
        level=level,
        format=(
            '{"time":"%(asctime)s","level":"%(levelname)s",'
            '"logger":"%(name)s","message":"%(message)s"}'
        ),
        datefmt="%Y-%m-%dT%H:%M:%S",
        force=True,
    )
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a named logger after ensuring logging is configured."""
    configure_logging()
    return logging.getLogger(name)
