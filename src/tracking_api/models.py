from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

# M2: request models and validation rules for order creation.


class Address(BaseModel):
    """Delivery address supplied with an order."""

    line1: str = Field(min_length=3, max_length=120)
    city: str = Field(min_length=2)
    pincode: str = Field(pattern=r"^[1-9][0-9]{5}$")


class OrderItem(BaseModel):
    """A single product line inside an order."""

    sku: str
    qty: int = Field(gt=0, le=20)
    unit_price: Decimal = Field(gt=0, decimal_places=2)


def calculate_total(items: list[OrderItem]) -> Decimal:
    """Return the order total using Decimal arithmetic."""
    return sum((item.qty * item.unit_price for item in items), Decimal("0"))


class OrderCreate(BaseModel):
    """Request body accepted when a customer places an order."""

    customer_name: str = Field(min_length=2, max_length=60)
    phone: str = Field(pattern=r"^[6-9][0-9]{9}$")
    address: Address
    items: list[OrderItem] = Field(min_length=1)
    payment_mode: Literal["PREPAID", "COD"]
    cod_amount: Decimal | None = None

    @model_validator(mode="after")
    def validate_payment(self) -> "OrderCreate":
        """Check that the COD amount matches the payment mode and order total."""
        total = calculate_total(self.items)

        if self.payment_mode == "COD":
            # COD orders must state the amount to collect on delivery.
            if "cod_amount" not in self.model_fields_set or self.cod_amount is None:
                raise ValueError("cod_amount is required for COD orders")
            if self.cod_amount != total:
                raise ValueError("cod_amount must equal the order total")
        else:
            # PREPAID orders must not send a COD amount at all.
            if "cod_amount" in self.model_fields_set:
                raise ValueError("cod_amount must not be supplied for PREPAID orders")

        return self


# Courier statuses already used by the fake courier server, plus the delivered
# status that couriers report through webhooks.
CourierStatus = Literal["PICKED_UP", "IN_TRANSIT", "OUT_FOR_DELIVERY", "DELIVERED"]


class OrderResponse(BaseModel):
    """Public view of an order returned by the API."""

    order_id: str
    status: Literal["CREATED", "CANCELLED"]
    # Latest courier-reported status, kept separate from the order status. It
    # stays null until a verified webhook updates the shipment.
    shipment_status: CourierStatus | None = None
    total: Decimal

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "order_id": "ORD-1001",
                "status": "CREATED",
                "shipment_status": "DELIVERED",
                "total": "499.00",
            }
        }
    )


class CourierTrackingResult(BaseModel):
    """Tracking information returned by one courier."""

    courier: str
    status: str
    last_update: datetime


class CourierError(BaseModel):
    """A courier that could not provide tracking information."""

    courier: str
    reason: str


class TrackingResponse(BaseModel):
    """Combined tracking results from all couriers."""

    order_id: str
    results: list[CourierTrackingResult]
    errors: list[CourierError]
    partial: bool


class WebhookEvent(BaseModel):
    """A courier webhook event describing a shipment status change."""

    event_id: str = Field(min_length=1, max_length=128)
    awb: str = Field(min_length=1, max_length=64)
    status: CourierStatus
    occurred_at: datetime


class WebhookAcceptedResponse(BaseModel):
    """Response returned as soon as a webhook event has been accepted."""

    accepted: bool = True
    # The field is omitted for a new event and set to true for a duplicate.
    duplicate: bool | None = None
