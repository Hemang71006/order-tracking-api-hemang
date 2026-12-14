"""FastAPI application: health check, orders and courier tracking endpoints."""

import asyncio
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Literal

import httpx
import requests
from fastapi import (
    APIRouter,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)

from tracking_api.config import Settings, get_settings
from tracking_api.couriers import (
    COURIER_BASE_URL,
    COURIER_NAMES,
    fetch_tracking,
)
from tracking_api.deps import (
    get_app_settings,
    get_http_client,
    get_repository,
    require_api_key,
)
from tracking_api.errors import (
    CourierServiceUnavailable,
    InvalidOrderState,
    OrderNotFound,
    register_exception_handlers,
)
from tracking_api.logging_config import configure_logging
from tracking_api.middleware import RequestIDMiddleware
from tracking_api.models import OrderCreate, OrderResponse, TrackingResponse
from tracking_api.repository import OrderRepository
from tracking_api.webhooks import ProcessedEventStore
from tracking_api.webhooks import router as webhook_router

# Every route on this router requires a valid X-API-Key header.
router = APIRouter(
    prefix="/v1/orders",
    tags=["orders"],
    dependencies=[Depends(require_api_key)],
)

# Demonstration routes are kept separate from the production API routes.
demo_router = APIRouter(prefix="/demo", tags=["demo"])


def _call_courier_blocking(courier: str, order_id: str) -> dict[str, Any]:
    """Call one courier with the synchronous requests library."""
    url = f"{COURIER_BASE_URL}/{courier}/track/{order_id}"
    response = requests.get(url, timeout=5)
    response.raise_for_status()
    return response.json()


@demo_router.get("/blocking/{order_id}")
async def demonstration_blocking(order_id: str) -> dict[str, Any]:
    """Demonstration only: synchronous calls block the event loop."""
    results = [_call_courier_blocking(courier, order_id) for courier in COURIER_NAMES]
    return {"mode": "blocking", "results": results}


@demo_router.get("/to-thread/{order_id}")
async def demonstration_to_thread(order_id: str) -> dict[str, Any]:
    """Demonstration: move synchronous calls to worker threads."""
    results = await asyncio.gather(
        *(
            asyncio.to_thread(_call_courier_blocking, courier, order_id)
            for courier in COURIER_NAMES
        )
    )
    return {"mode": "to_thread", "results": list(results)}


@demo_router.get("/async/{order_id}")
async def demonstration_async(
    order_id: str,
    client: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_app_settings),
) -> dict[str, Any]:
    """Demonstration: native async HTTP, the production approach."""
    results, errors = await fetch_tracking(
        client, order_id, settings.courier_timeout_seconds
    )
    return {"mode": "async", "results": results, "errors": errors}


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Create one shared HTTP client for courier calls and close it on shutdown."""
    application.state.http_client = httpx.AsyncClient()
    yield
    await application.state.http_client.aclose()


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(
    order: OrderCreate,
    response: Response,
    repository: OrderRepository = Depends(get_repository),
) -> OrderResponse:
    """Create a new order and return its public details."""
    record = repository.create_order(order)
    # Tell the client where the new order can be fetched.
    response.headers["Location"] = f"/v1/orders/{record['order_id']}"
    return OrderResponse(**record)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
) -> OrderResponse:
    """Return one order by its ID."""
    record = repository.get_order(order_id)
    if record is None:
        raise OrderNotFound(order_id)
    return OrderResponse(**record)


@router.get("/{order_id}/tracking", response_model=TrackingResponse)
async def get_order_tracking(
    order_id: str,
    response: Response,
    repository: OrderRepository = Depends(get_repository),
    client: httpx.AsyncClient = Depends(get_http_client),
    settings: Settings = Depends(get_app_settings),
) -> TrackingResponse:
    """Fetch tracking information from all couriers concurrently."""
    if repository.get_order(order_id) is None:
        raise OrderNotFound(order_id)

    results, errors = await fetch_tracking(
        client, order_id, settings.courier_timeout_seconds
    )

    # If every courier failed, report a service failure instead of empty data.
    if not results:
        raise CourierServiceUnavailable()

    partial = bool(errors)
    response.headers["X-Partial-Result"] = "true" if partial else "false"
    return TrackingResponse(
        order_id=order_id,
        results=results,
        errors=errors,
        partial=partial,
    )


@router.get("", response_model=list[OrderResponse])
def list_orders(
    response: Response,
    repository: OrderRepository = Depends(get_repository),
    status_filter: Literal["CREATED", "CANCELLED"] | None = Query(
        default=None, alias="status"
    ),
    limit: int = Query(default=10, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[OrderResponse]:
    """Return a filtered, paginated list of orders."""
    orders, total = repository.list_orders(status_filter, limit, offset)
    response.headers["X-Total-Count"] = str(total)
    return [OrderResponse(**order) for order in orders]


@router.delete(
    "/{order_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def cancel_order(
    order_id: str,
    repository: OrderRepository = Depends(get_repository),
) -> Response:
    """Cancel an order unless it already has a shipment in transit."""
    record = repository.get_order(order_id)
    if record is None:
        raise OrderNotFound(order_id)
    if repository.is_in_transit(order_id):
        raise InvalidOrderState("Order cannot be cancelled in its current state")

    repository.cancel_order(order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    The repository lives on the application instance so it can be injected
    into routes through deps.py instead of being a global variable.
    """
    # Configure request-aware logging before the first request is handled.
    configure_logging()
    settings = get_settings()

    application = FastAPI(
        title="Unified Order Tracking API",
        version="0.1.0",
        description="Track orders from multiple courier partners in one place.",
        lifespan=lifespan,
    )
    application.state.repository = OrderRepository()
    application.state.settings = settings
    application.state.processed_events = ProcessedEventStore()

    # Give every request an ID and format all errors with one contract.
    application.add_middleware(RequestIDMiddleware)
    register_exception_handlers(application)

    # Health check endpoint: public, confirms the service is running.
    @application.get("/health", status_code=200)
    def health_check() -> dict[str, str]:
        """Return the service status and current API version."""
        return {"status": "ok", "version": "0.1.0"}

    # Readiness check: public, confirms essential resources were initialized.
    @application.get("/ready", status_code=200)
    def readiness_check(request: Request) -> dict[str, str]:
        """Return ready only when settings and the shared HTTP client exist."""
        settings = getattr(request.app.state, "settings", None)
        http_client = getattr(request.app.state, "http_client", None)
        if settings is None or http_client is None or http_client.is_closed:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Application is not ready",
            )
        return {"status": "ready"}

    # All order routes live under the /v1 prefix and require an API key.
    application.include_router(router)
    # Courier webhooks use the same /v1 API key protection.
    application.include_router(webhook_router)
    # Demo routes are public and exist only for the async comparison.
    application.include_router(demo_router)
    return application


# Module-level app instance so Uvicorn can start it with:
# uvicorn tracking_api.main:app --reload
app = create_app()
