from typing import Literal

from fastapi import APIRouter, FastAPI, HTTPException, Query, Response, status

from tracking_api.models import OrderCreate, OrderResponse
from tracking_api.repository import OrderRepository

# Unified Order Tracking API: health check plus order endpoints (M1 and M3).

router = APIRouter(prefix="/v1/orders", tags=["orders"])
repository = OrderRepository()


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_order(order: OrderCreate, response: Response) -> OrderResponse:
    """Create a new order and return its public details."""
    record = repository.create_order(order)
    # Tell the client where the new order can be fetched.
    response.headers["Location"] = f"/v1/orders/{record['order_id']}"
    return OrderResponse(**record)


@router.get("/{order_id}", response_model=OrderResponse)
def get_order(order_id: str) -> OrderResponse:
    """Return one order by its ID."""
    record = repository.get_order(order_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    return OrderResponse(**record)


@router.get("", response_model=list[OrderResponse])
def list_orders(
    response: Response,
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
def cancel_order(order_id: str) -> Response:
    """Cancel an order unless it already has a shipment in transit."""
    record = repository.get_order(order_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order not found",
        )
    if repository.is_in_transit(order_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order cannot be cancelled while a shipment is in transit",
        )

    repository.cancel_order(order_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Using a factory function keeps application setup in one place and makes
    the app easy to create in tests later.
    """
    application = FastAPI(
        title="Unified Order Tracking API",
        version="0.1.0",
        description="Track orders from multiple courier partners in one place.",
    )

    # Health check endpoint: confirms the service is up and reports its version.
    @application.get("/health", status_code=200)
    def health_check() -> dict[str, str]:
        """Return the service status and current API version."""
        return {"status": "ok", "version": "0.1.0"}

    # All order routes live under the /v1 prefix.
    application.include_router(router)
    return application


# Module-level app instance so Uvicorn can start it with:
# uvicorn tracking_api.main:app --reload
app = create_app()
