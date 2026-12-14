"""Middleware that gives every request an ID, timing and request-aware logs."""

import logging
import re
import time
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from tracking_api.request_context import reset_request_id, set_request_id

logger = logging.getLogger(__name__)

# Accept only short IDs made of characters that are safe in headers and logs.
REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Reuse a valid X-Request-ID or create one, then time the request."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        incoming_request_id = request.headers.get("X-Request-ID")
        # Replace missing or unsafe IDs so every request still has a traceable ID.
        if incoming_request_id and REQUEST_ID_PATTERN.fullmatch(incoming_request_id):
            request_id = incoming_request_id
        else:
            request_id = f"req-{uuid4().hex[:8]}"

        request.state.request_id = request_id
        # Make the ID available to logging anywhere during this request.
        token = set_request_id(request_id)
        started_at = time.perf_counter()
        request.state.started_at = started_at

        try:
            try:
                response = await call_next(request)
            except Exception:
                elapsed_ms = (time.perf_counter() - started_at) * 1000
                # Log the failed request before the exception reaches the outer
                # server error handler. The error handler builds the 500 response.
                logger.info(
                    "%s %s 500 %.0fms",
                    request.method,
                    request.url.path,
                    elapsed_ms,
                )
                raise

            elapsed_ms = (time.perf_counter() - started_at) * 1000

            # Add tracing headers to successful and error responses.
            response.headers["X-Request-ID"] = request_id
            response.headers["X-Process-Time-ms"] = f"{elapsed_ms:.2f}"

            logger.info(
                "%s %s %s %.0fms",
                request.method,
                request.url.path,
                response.status_code,
                elapsed_ms,
            )
            return response
        finally:
            # Reset the context variable so later work cannot inherit this ID.
            reset_request_id(token)
