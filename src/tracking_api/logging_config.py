"""Application logging configuration that includes the current request ID."""

import logging

from tracking_api.request_context import get_request_id

# M9: one request-aware log format is shared by requests, webhooks and errors.

LOG_FORMAT = "%(asctime)s %(levelname)s %(request_id)s %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# Prevent duplicate handlers when create_app() is called more than once.
_logging_configured = False


class RequestIDLogFilter(logging.Filter):
    """Attach the request ID from contextvars to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


def configure_logging() -> None:
    """Configure one application log handler with request-ID support."""
    global _logging_configured
    if _logging_configured:
        return

    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
    handler.addFilter(RequestIDLogFilter())

    root_logger = logging.getLogger()
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    _logging_configured = True
