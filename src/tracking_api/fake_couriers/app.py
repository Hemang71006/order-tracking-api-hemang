"""Fake courier server used to demonstrate async versus blocking calls."""

import asyncio
import random
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class FakeCourierSettings(BaseSettings):
    """Separate configuration for the fake courier server only."""

    # Optional global delay that overrides every per-courier delay.
    fake_courier_delay_seconds: float | None = Field(default=None, ge=0)

    fake_courier_swiftkart_delay_seconds: float = Field(default=0.6, ge=0)
    fake_courier_dashline_delay_seconds: float = Field(default=0.7, ge=0)
    fake_courier_bluepost_delay_seconds: float = Field(default=0.5, ge=0)

    # Probability (0.0 to 1.0) that a courier request returns a 503 error.
    fake_courier_failure_rate: float = Field(default=0.0, ge=0, le=1)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = FakeCourierSettings()

COURIER_DELAYS = {
    "swiftkart": settings.fake_courier_swiftkart_delay_seconds,
    "dashline": settings.fake_courier_dashline_delay_seconds,
    "bluepost": settings.fake_courier_bluepost_delay_seconds,
}

COURIER_STATUSES = {
    "swiftkart": "IN_TRANSIT",
    "dashline": "OUT_FOR_DELIVERY",
    "bluepost": "PICKED_UP",
}

app = FastAPI(
    title="Fake Courier Server",
    description="Local courier simulator for the Unified Order Tracking API.",
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Confirm that the fake courier server is running."""
    return {"status": "ok"}


@app.get("/{courier}/track/{order_id}")
async def track_order(courier: str, order_id: str) -> dict[str, str]:
    """Return a predictable tracking response after an artificial delay."""
    if courier not in COURIER_STATUSES:
        raise HTTPException(status_code=404, detail="Unknown courier")

    # Controlled failure simulation for testing partial results.
    if random.random() < settings.fake_courier_failure_rate:
        raise HTTPException(status_code=503, detail="Simulated courier failure")

    delay = settings.fake_courier_delay_seconds
    if delay is None:
        delay = COURIER_DELAYS[courier]
    await asyncio.sleep(delay)

    last_update = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "courier": courier,
        "order_id": order_id,
        "status": COURIER_STATUSES[courier],
        "last_update": last_update,
    }
