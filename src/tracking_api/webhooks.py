"""Signed courier webhook endpoint and background processing."""

import hashlib
import hmac
import logging
import re
import threading

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from tracking_api.config import Settings
from tracking_api.deps import get_app_settings, get_repository, require_api_key
from tracking_api.errors import InvalidWebhookSignature
from tracking_api.models import WebhookAcceptedResponse, WebhookEvent
from tracking_api.repository import OrderRepository

# M8: verify courier webhooks with HMAC-SHA256, then update the order after the
# 202 response has been sent so slow processing does not delay the courier.

logger = logging.getLogger(__name__)

SIGNATURE_PREFIX = "sha256="
SHA256_HEX_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")

# All webhook routes use the same API key protection as the other /v1 routes.
router = APIRouter(
    prefix="/v1/webhooks",
    tags=["webhooks"],
    dependencies=[Depends(require_api_key)],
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


def _parse_event(raw_body: bytes) -> WebhookEvent:
    """Validate a verified webhook body with the WebhookEvent model."""
    try:
        return WebhookEvent.model_validate_json(raw_body)
    except ValidationError as exc:
        # Reuse the M5 handler so invalid webhook bodies use the same 422 format.
        raise RequestValidationError(exc.errors()) from exc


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
)
async def receive_courier_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_app_settings),
    repository: OrderRepository = Depends(get_repository),
    events: ProcessedEventStore = Depends(get_event_store),
) -> WebhookAcceptedResponse:
    """Verify, validate and accept a signed courier webhook event."""
    # Read the exact bytes that the courier signed.
    raw_body = await request.body()
    _verify_signature(
        raw_body,
        request.headers.get("X-Signature"),
        settings.webhook_secret,
    )

    # Only parse the body after the signature has been verified.
    event = _parse_event(raw_body)

    if not events.reserve(event.event_id):
        logger.info("Ignored duplicate webhook event %s", event.event_id)
        return WebhookAcceptedResponse(accepted=True, duplicate=True)

    background_tasks.add_task(process_courier_event, event, repository)
    logger.info("Accepted webhook event %s for background processing", event.event_id)
    return WebhookAcceptedResponse(accepted=True)
