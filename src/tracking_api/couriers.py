"""Asynchronous gateway that fetches tracking data from courier services."""

import asyncio

import httpx

from tracking_api.models import CourierError, CourierTrackingResult

COURIER_NAMES = ("swiftkart", "dashline", "bluepost")

# The fake courier server (started separately) listens on this address.
COURIER_BASE_URL = "http://127.0.0.1:9000"

# Cap how many courier calls may run at the same time.
MAX_CONCURRENT_CALLS = 10


async def _fetch_one(
    client: httpx.AsyncClient,
    courier: str,
    order_id: str,
    timeout: float,
    semaphore: asyncio.Semaphore,
) -> CourierTrackingResult | CourierError:
    """Fetch one courier and convert any failure into a CourierError."""
    url = f"{COURIER_BASE_URL}/{courier}/track/{order_id}"

    try:
        # The semaphore limits how many calls are in flight together.
        async with semaphore:
            response = await client.get(url, timeout=timeout)
            response.raise_for_status()
            data = response.json()

        return CourierTrackingResult(
            courier=courier,
            status=data["status"],
            last_update=data["last_update"],
        )
    except httpx.TimeoutException:
        return CourierError(courier=courier, reason=f"timeout after {timeout}s")
    except httpx.HTTPError:
        return CourierError(courier=courier, reason="courier request failed")
    except (KeyError, TypeError, ValueError):
        return CourierError(courier=courier, reason="invalid courier response")


async def fetch_tracking(
    client: httpx.AsyncClient,
    order_id: str,
    timeout: float,
) -> tuple[list[CourierTrackingResult], list[CourierError]]:
    """Call every courier concurrently and separate successes from failures."""
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_CALLS)
    tasks = [
        _fetch_one(client, courier, order_id, timeout, semaphore)
        for courier in COURIER_NAMES
    ]

    # return_exceptions=True keeps one unexpected error from cancelling the rest.
    outcomes = await asyncio.gather(*tasks, return_exceptions=True)

    results: list[CourierTrackingResult] = []
    errors: list[CourierError] = []
    for courier, outcome in zip(COURIER_NAMES, outcomes):
        # Cancellation (and similar BaseException-only signals) must propagate
        # instead of being reported as an ordinary courier failure.
        if isinstance(outcome, BaseException) and not isinstance(outcome, Exception):
            raise outcome
        if isinstance(outcome, CourierError):
            errors.append(outcome)
        elif isinstance(outcome, Exception):
            errors.append(
                CourierError(courier=courier, reason="unexpected courier error")
            )
        else:
            results.append(outcome)

    return results, errors
