"""Domain exceptions and the shared JSON error contract for the API."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


class OrderNotFound(Exception):
    """Raised when an order with the requested ID does not exist."""

    def __init__(self, order_id: str) -> None:
        self.order_id = order_id
        super().__init__(f"Order {order_id} not found")


class InvalidOrderState(Exception):
    """Raised when an action is not allowed for the current order state."""

    def __init__(
        self, message: str = "Order cannot be cancelled in its current state"
    ) -> None:
        self.message = message
        super().__init__(message)


class CourierServiceUnavailable(Exception):
    """Raised when every courier tracking request fails."""

    def __init__(self, message: str = "Courier tracking services are unavailable"):
        self.message = message
        super().__init__(message)


class InvalidWebhookSignature(Exception):
    """Raised when a webhook request has a missing or invalid signature."""

    def __init__(self, message: str = "Invalid or missing webhook signature") -> None:
        self.message = message
        super().__init__(message)


# Stable error codes for common HTTP statuses raised by FastAPI or Starlette.
HTTP_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "INVALID_ORDER_STATE",
    422: "VALIDATION_ERROR",
    429: "TOO_MANY_REQUESTS",
}


def _get_request_id(request: Request) -> str:
    """Return the request ID stored by RequestIDMiddleware."""
    return getattr(request.state, "request_id", "req-unknown")


def error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Build one error response using the shared contract."""
    request_id = _get_request_id(request)
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    error["request_id"] = request_id

    response_headers = {"X-Request-ID": request_id}
    if headers:
        response_headers.update(headers)

    return JSONResponse(
        status_code=status_code,
        content={"error": error},
        headers=response_headers,
    )


async def order_not_found_handler(request: Request, exc: OrderNotFound) -> JSONResponse:
    """Map an unknown order to HTTP 404."""
    return error_response(
        request,
        status.HTTP_404_NOT_FOUND,
        "ORDER_NOT_FOUND",
        str(exc),
    )


async def invalid_order_state_handler(
    request: Request, exc: InvalidOrderState
) -> JSONResponse:
    """Map a disallowed order operation to HTTP 409."""
    return error_response(
        request,
        status.HTTP_409_CONFLICT,
        "INVALID_ORDER_STATE",
        str(exc),
    )


async def courier_service_unavailable_handler(
    request: Request, exc: CourierServiceUnavailable
) -> JSONResponse:
    """Map a total courier outage to HTTP 502."""
    return error_response(
        request,
        status.HTTP_502_BAD_GATEWAY,
        "COURIER_UNAVAILABLE",
        str(exc),
    )


async def invalid_webhook_signature_handler(
    request: Request, exc: InvalidWebhookSignature
) -> JSONResponse:
    """Reject a webhook request whose signature could not be verified."""
    # Only the failure is logged; the secret and the raw body are never logged.
    logger.warning("Rejected webhook request: %s", exc)
    return error_response(
        request,
        status.HTTP_401_UNAUTHORIZED,
        "INVALID_SIGNATURE",
        str(exc),
    )


async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Convert request validation errors into the shared details format."""
    details = [
        {
            "field": ".".join(str(part) for part in error["loc"] if part != "body"),
            "issue": error["msg"],
        }
        for error in exc.errors()
    ]
    return error_response(
        request,
        422,
        "VALIDATION_ERROR",
        "Request validation failed",
        details,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    """Format HTTP exceptions such as 401 and 404 with a stable code."""
    code = HTTP_ERROR_CODES.get(exc.status_code, "HTTP_ERROR")
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return error_response(
        request,
        exc.status_code,
        code,
        message,
        headers=dict(exc.headers or {}),
    )


async def unexpected_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Log unexpected errors and return a generic response without details."""
    logger.exception("Unhandled error while processing %s", request.url.path)
    return error_response(
        request,
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "INTERNAL",
        "Internal server error",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all application-level exception handlers."""
    app.add_exception_handler(OrderNotFound, order_not_found_handler)  # type: ignore[arg-type]
    app.add_exception_handler(InvalidOrderState, invalid_order_state_handler)  # type: ignore[arg-type]
    app.add_exception_handler(
        CourierServiceUnavailable, courier_service_unavailable_handler  # type: ignore[arg-type]
    )
    app.add_exception_handler(
        InvalidWebhookSignature, invalid_webhook_signature_handler  # type: ignore[arg-type]
    )
    app.add_exception_handler(RequestValidationError, validation_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unexpected_exception_handler)
