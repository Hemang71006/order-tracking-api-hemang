"""Signed courier webhook endpoint and background processing."""

import hashlib
import hmac
import logging
import re
import threading
from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import APIRouter, BackgroundTasks, Body, Depends, Request, Response, status
from fastapi.routing import APIRoute

from tracking_api.config import Settings
from tracking_api.deps import check_api_key, get_repository, require_api_key
from tracking_api.errors import InvalidWebhookSignature
from tracking_api.models import WebhookAcceptedResponse, WebhookEvent
from tracking_api.repository import OrderRepository

# M8: verify courier webhooks with HMAC-SHA256, then update the order after the
# 202 response has been sent so slow processing does not delay the courier.

logger = logging.getLogger(__name__)

SIGNATURE_PREFIX = "sha256="
SHA256_HEX_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")

# Swagger UI documents X-Signature as a required header. The request body is
# declared on the endpoint with Body(...) so FastAPI generates the schema.
WEBHOOK_OPENAPI_EXTRA: dict[str, object] = {
    "parameters": [
        {
            "name": "X-Signature",
            "in": "header",
            "required": True,
            "schema": {
                "type": "string",
                "pattern": "^sha256=[0-9a-fA-F]{64}$",
            },
            "description": (
                "HMAC-SHA256 digest of the exact request body bytes, prefixed "
                "with 'sha256='."
            ),
        }
    ],
}


class SignedWebhookRoute(APIRoute):
    """Verify the API key and raw-body signature before body validation."""

    def get_route_handler(
        self,
    ) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        original_handler = super().get_route_handler()

        async def verify_then_handle(request: Request) -> Response:
            settings: Settings = request.app.state.settings
            # Keep the existing order: API key first, then the signature over
            # the exact bytes before FastAPI parses or validates the JSON body.
            check_api_key(request.headers.get("X-API-Key"), settings)
            raw_body = await request.body()
            _verify_signature(
                raw_body,
                request.headers.get("X-Signature"),
                settings.webhook_secret,
            )
            return await original_handler(request)

        return verify_then_handle


# All webhook routes use the same API key protection as the other /v1 routes.
router = APIRouter(
    prefix="/v1/webhooks",
    tags=["webhooks"],
    dependencies=[Depends(require_api_key)],
    route_class=SignedWebhookRoute,
    strict_content_type=False,
)


class ProcessedEventStore:
    """Track accepted webhook event IDs in memory to ignore duplicates."""

    def __init__(self) -> None:
        self._event_ids: set[str] = set()
        self._lock = threading.Lock()

    def reserve(self, event_id: str) -> bool:
        """Reserve an event ID and report whether it was already reserved."""
        with self._lock:
            if event_id in self._event_ids:
                return False
            # Reserve before scheduling so nearby duplicate requests are ignored.
            self._event_ids.add(event_id)
            return True


def get_event_store(request: Request) -> ProcessedEventStore:
    """Return the event store created for the current application instance."""
    return request.app.state.processed_events


def _verify_signature(
    raw_body: bytes,
    signature_header: str | None,
    secret: str,
) -> None:
    """Check the X-Signature header against the HMAC of the raw request body."""
    if signature_header is None or not signature_header.startswith(SIGNATURE_PREFIX):
        raise InvalidWebhookSignature()

    received_signature = signature_header[len(SIGNATURE_PREFIX) :]
    if SHA256_HEX_PATTERN.fullmatch(received_signature) is None:
        raise InvalidWebhookSignature()

    expected_signature = hmac.new(
        secret.encode("utf-8"), raw_body, hashlib.sha256
    ).hexdigest()
    # compare_digest avoids leaking information through timing differences.
    if not hmac.compare_digest(expected_signature, received_signature.lower()):
        raise InvalidWebhookSignature()


def process_courier_event(event: WebhookEvent, repository: OrderRepository) -> None:
    """Update the matching order after the webhook response has been sent."""
    try:
        updated = repository.update_shipment_status(event.awb, event.status)
    except Exception:
        # Background tasks must log failures instead of raising a second response.
        logger.exception("Failed to process webhook event %s", event.event_id)
        return

    if not updated:
        logger.warning(
            "Webhook event %s references unknown order or AWB %s",
            event.event_id,
            event.awb,
        )
        return

    logger.info(
        "Webhook event %s updated shipment %s to %s",
        event.event_id,
        event.awb,
        event.status,
    )


@router.post(
    "/courier",
    response_model=WebhookAcceptedResponse,
    response_model_exclude_none=True,
    status_code=status.HTTP_202_ACCEPTED,
    openapi_extra=WEBHOOK_OPENAPI_EXTRA,
)
async def receive_courier_webhook(
    event: Annotated[
        WebhookEvent,
        Body(
            openapi_examples={
                "delivered": {
                    "summary": "Delivered courier event",
                    "value": {
                        "event_id": "evt-501",
                        "awb": "ORD-1003",
                        "status": "DELIVERED",
                        "occurred_at": "2026-12-17T10:00:00Z",
                    },
                }
            }
        ),
    ],
    background_tasks: BackgroundTasks,
    repository: OrderRepository = Depends(get_repository),
    events: ProcessedEventStore = Depends(get_event_store),
) -> WebhookAcceptedResponse:
    """Verify, validate and accept a signed courier webhook event.

    The request body is a JSON object with ``event_id``, ``awb``, ``status``
    and ``occurred_at``. It must include the ``X-API-Key`` header and an
    ``X-Signature`` header containing ``sha256=<hex digest>`` calculated from
    the exact request body bytes.
    """
    # SignedWebhookRoute already verified the signature over the exact raw body
    # bytes before FastAPI parsed and validated the JSON into WebhookEvent.
    if not events.reserve(event.event_id):
        logger.info("Ignored duplicate webhook event %s", event.event_id)
        return WebhookAcceptedResponse(accepted=True, duplicate=True)

    background_tasks.add_task(process_courier_event, event, repository)
    logger.info("Accepted webhook event %s for background processing", event.event_id)
    return WebhookAcceptedResponse(accepted=True)
