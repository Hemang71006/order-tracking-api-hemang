"""Request-scoped context variables shared by middleware and logging."""

from contextvars import ContextVar, Token

# M9: keep the current request ID available to every layer of the application.

# Fallback used by log lines that are written outside an HTTP request.
REQUEST_ID_DEFAULT = "-"

request_id_var: ContextVar[str] = ContextVar(
    "request_id",
    default=REQUEST_ID_DEFAULT,
)


def get_request_id() -> str:
    """Return the request ID stored in the current context."""
    return request_id_var.get()


def set_request_id(request_id: str) -> Token[str]:
    """Store a request ID in the current context and return a reset token."""
    return request_id_var.set(request_id)


def reset_request_id(token: Token[str]) -> None:
    """Restore the previous context value after a request has finished."""
    request_id_var.reset(token)
