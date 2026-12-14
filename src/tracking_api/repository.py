from typing import Any

from tracking_api.models import OrderCreate, calculate_total

# M3: simple in-memory storage for orders, kept separate from the API routes.


class OrderRepository:
    """Store orders in a dictionary and provide basic order operations."""

    def __init__(self) -> None:
        self._orders: dict[str, dict[str, Any]] = {}
        self._next_order_number = 1001

    def create_order(self, order_data: OrderCreate) -> dict[str, Any]:
        """Store a new order, assign it an ID and return the stored record."""
        order_id = f"ORD-{self._next_order_number}"
        self._next_order_number += 1

        order = {
            "order_id": order_id,
            "status": "CREATED",
            "total": calculate_total(order_data.items),
            "customer_name": order_data.customer_name,
            "phone": order_data.phone,
            "address": order_data.address.model_dump(),
            "items": [item.model_dump() for item in order_data.items],
            "payment_mode": order_data.payment_mode,
            # Internal flag used when courier shipments update the order.
            "shipment_in_transit": False,
            # Latest status received from a courier webhook.
            "shipment_status": None,
        }
        self._orders[order_id] = order
        return order

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Return one stored order, or None when it does not exist."""
        return self._orders.get(order_id)

    def list_orders(
        self, status: str | None, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        """Return a page of orders and the total number of matches."""
        matching_orders = [
            order
            for order in self._orders.values()
            if status is None or order["status"] == status
        ]
        page = matching_orders[offset : offset + limit]
        return page, len(matching_orders)

    def mark_shipment_in_transit(self, order_id: str) -> bool:
        """Mark a shipment as in transit for an existing order.

        Returns True when the order was updated and False when the order does
        not exist, so callers can decide how to report the problem.
        """
        order = self._orders.get(order_id)
        if order is None:
            return False
        order["shipment_in_transit"] = True
        return True

    def update_shipment_status(self, awb: str, status: str) -> bool:
        """Store the latest courier status for the matching order.

        Orders do not store a separate AWB field yet, so the shipment reference
        is matched against the order ID. Returns False when no order matches.
        """
        order = self._orders.get(awb)
        if order is None:
            return False

        order["shipment_status"] = status
        # A delivered shipment is no longer in transit.
        order["shipment_in_transit"] = status != "DELIVERED"
        return True

    def is_in_transit(self, order_id: str) -> bool:
        """Return True when the order already has a shipment in transit."""
        order = self._orders.get(order_id)
        return bool(order and order["shipment_in_transit"])

    def cancel_order(self, order_id: str) -> None:
        """Mark an existing order as cancelled."""
        self._orders[order_id]["status"] = "CANCELLED"
