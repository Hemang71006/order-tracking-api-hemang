"""Middleware that gives every request an ID for logging and error responses."""

from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Reuse X-Request-ID from the client or generate a new request ID."""

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        # Respect a client-supplied ID so requests can be traced end to end.
        request_id = request.headers.get("X-Request-ID") or f"req-{uuid4().hex[:8]}"
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response
