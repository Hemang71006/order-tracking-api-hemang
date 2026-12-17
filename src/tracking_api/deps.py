"""Shared FastAPI dependencies for storage, HTTP client and authentication."""

import httpx
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader

from tracking_api.config import Settings
from tracking_api.repository import OrderRepository

# Read the API key from the X-API-Key header. auto_error=False lets us return
# the same 401 response for both a missing and an incorrect key.
api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def get_app_settings(request: Request) -> Settings:
    """Return the settings stored on the current application instance."""
    return request.app.state.settings


def get_repository(request: Request) -> OrderRepository:
    """Return the repository created for the current application instance."""
    return request.app.state.repository


def get_http_client(request: Request) -> httpx.AsyncClient:
    """Return the shared HTTP client created during application startup."""
    return request.app.state.http_client


def check_api_key(api_key: str | None, settings: Settings) -> None:
    """Raise 401 unless the supplied API key matches a configured key."""
    if api_key is None or api_key not in settings.api_keys:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )


def require_api_key(
    api_key: str | None = Security(api_key_header),
    settings: Settings = Depends(get_app_settings),
) -> None:
    """Allow the request only when X-API-Key matches a configured key."""
    check_api_key(api_key, settings)
