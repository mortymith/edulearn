"""
Structured logging configuration.
Provides a pre-configured logger instance for the application.
"""

import json
import logging
import sys
from datetime import UTC, datetime

from app.core.settings import settings


class JSONFormatter(logging.Formatter):
    """Produces JSON-formatted log records optimized for production log aggregators."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        # Capture traceback if present
        if record.exc_info and record.exc_info[0] is not None:
            log_data["exception"] = self.formatException(record.exc_info)
        # Attach custom extra fields (e.g., request_id, user_id)
        for key, value in record.__dict__.items():
            if key not in log_data and key not in (
                "args",
                "exc_info",
                "exc_text",
                "stack_info",
                "msg",
                "created",
                "relativeCreated",
                "thread",
                "threadName",
                "processName",
                "process",
            ):
                log_data[key] = value
        return json.dumps(log_data, default=str)


def _configure_logger() -> logging.Logger:
    """Configure and return the application logger based on environment settings."""
    logger = logging.getLogger("app")
    # Safely resolve level string to logging constant
    level = getattr(logging, settings.LOG_LEVEL.value, logging.INFO)
    logger.setLevel(level)
    logger.propagate = False

    # Avoid duplicate handlers on hot-reload (uvicorn --reload)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setLevel(level)

        if settings.LOG_FORMAT == "json":
            handler.setFormatter(JSONFormatter())
        else:
            handler.setFormatter(
                logging.Formatter(
                    "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S",
                )
            )
        logger.addHandler(handler)

        # Optional file handler for local development or audit trails
        if settings.LOG_FILE:
            file_handler = logging.FileHandler(settings.LOG_FILE)
            file_handler.setLevel(level)
            file_handler.setFormatter(JSONFormatter())
            logger.addHandler(file_handler)

    return logger


# Pre-configured logger instance ready for import across the codebase
logger = _configure_logger()
