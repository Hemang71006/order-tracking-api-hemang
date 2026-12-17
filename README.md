# Unified Order Tracking API

A REST API built with **FastAPI** that lets an online store manage orders and
track shipments with multiple courier partners from a single service.

## Overview and business context

Online stores often work with several courier companies, each with its own
tracking page and update format. Staff must open each site separately to follow
a parcel, which is slow and error-prone. This API keeps order and tracking
information in one place, reports delivery status consistently, and gives
customer support a reliable source of tracking data.

## Current scope

- Public health and readiness checks plus API-key-protected order routes.
- Concurrent tracking, signed webhooks and background status updates.
- Request IDs, processing-time headers and request-aware logging.
- A fake courier server, comparison demos, in-memory storage and Docker.

Orders are stored in memory. Every `/v1` route requires an API key, and all
failures use one JSON error format with a request ID. FastAPI generates the
OpenAPI schema and Swagger UI automatically.

## Technology stack

| Technology | Purpose |
|------------|---------|
| Python, FastAPI, Uvicorn | Language, web framework and ASGI server |
| Pydantic, pydantic-settings | Validation and environment-based settings |
| HTTPX, requests | Async courier calls; `requests` only in demos |
| Docker | Container image for running the API |

## Project structure

```text
order-tracking-api-hemang/
├── src/tracking_api/
│   ├── main.py, config.py, deps.py    # App factory, settings, dependencies
│   ├── models.py, repository.py       # Models and in-memory storage
│   ├── couriers.py                    # Async courier gateway
│   ├── webhooks.py                    # Signed webhooks and background updates
│   ├── errors.py, middleware.py       # Error contract, request ID and timing
│   ├── request_context.py             # ContextVar holding the request ID
│   ├── logging_config.py              # Request-ID-aware logging
│   └── fake_couriers/app.py           # Fake courier server
├── .dockerignore, Dockerfile          # Container build
├── .env.example, .gitignore
├── pyproject.toml, requirements-dev.txt
└── README.md
```

The local `.venv/` folder is created during setup and is excluded from Git.

## Getting started (Windows)

Prerequisites: Python 3.10 or newer and a command prompt opened in the project
folder.

1. Create and activate a virtual environment, then install the project in
   editable mode and the development tools:

   ```cmd
   py -m venv .venv
   .venv\Scripts\activate
   python -m pip install -e .
   python -m pip install -r requirements-dev.txt
   ```

2. Create the local environment file. It is ignored by Git and must never
   contain real secrets.

   ```cmd
   copy .env.example .env
   ```

3. Start the API at `http://localhost:8000`. `--reload` restarts it when source
   files change.

   ```cmd
   uvicorn tracking_api.main:app --reload
   ```

4. Start the fake courier server in a second terminal and leave it running while
   using the tracking and demo endpoints. It listens on
   `http://localhost:9000`.

   ```cmd
   uvicorn tracking_api.fake_couriers.app:app --port 9000
   ```

## Configuration

Settings are read from environment variables and an optional `.env` file.

| Variable | Default | Description |
|----------|---------|-------------|
| `API_KEYS` | `key-123` | Comma-separated list of accepted API keys |
| `COURIER_TIMEOUT_SECONDS` | `2.0` | Timeout for each courier request (must be greater than 0) |
| `WEBHOOK_SECRET` | `development-secret-change-me` | HMAC-SHA256 secret for webhooks (must not be empty) |

`API_KEYS=key-123,key-456` accepts both keys. Empty or invalid values stop the
application at startup instead of running with unsafe configuration. The
default `WEBHOOK_SECRET` is for local development only; use a private value in
any shared environment. It is never returned or logged, including in errors.

The fake courier server reads its own `FAKE_COURIER_*` variables, described in
[Fake courier server](#fake-courier-server); the main application ignores them.

## API endpoints

All `/v1` endpoints, including the courier webhook, require a valid API key in
the `X-API-Key` header. `GET /health` and `GET /ready` are public. A missing or
incorrect key returns `401 Unauthorized`.

| Method and path | Success | Errors |
|-----------------|---------|--------|
| `GET /health` | `200` | - |
| `GET /ready` | `200` | `503` |
| `POST /v1/orders` | `201` + `Location` | `401`, `422` |
| `GET /v1/orders/{order_id}` | `200` | `401`, `404` |
| `GET /v1/orders` | `200` + `X-Total-Count` | `401`, `422` |
| `DELETE /v1/orders/{order_id}` | `204` | `401`, `404`, `409` |
| `GET /v1/orders/{order_id}/tracking` | `200` + `X-Partial-Result` | `401`, `404`, `502` |
| `POST /v1/webhooks/courier` | `202` | `401`, `422` |

### Public endpoints

`GET /health` returns `200` with `{"status": "ok", "version": "0.1.0"}`.
`GET /ready` returns `200` with `{"status": "ready"}` after confirming that
settings and the shared HTTP client were initialized; it does not call any
courier service. Both endpoints are public.

```cmd
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
```

If an essential resource is missing or the HTTP client is closed, `/ready`
returns `503 Service Unavailable` using the shared error format.

### Create an order

Save this example as `order.json`:

```json
{
  "customer_name": "Asha",
  "phone": "9876543210",
  "address": {"line1": "12 Anna Salai", "city": "Chennai", "pincode": "600002"},
  "items": [{"sku": "SKU-1", "qty": 2, "unit_price": "249.50"}],
  "payment_mode": "COD",
  "cod_amount": "499.00"
}
```

```cmd
curl -i -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -H "X-API-Key: key-123" -d @order.json
```

The response is `201 Created` with a `Location` header such as
`/v1/orders/ORD-1001` and the public order fields:

```json
{"order_id": "ORD-1001", "status": "CREATED", "shipment_status": null, "total": "499.00"}
```

`shipment_status` stays `null` until a verified courier webhook updates the
shipment.

### Read and cancel orders

Fetch one order by ID (`200` when it exists, `404` otherwise):

```cmd
curl -i -H "X-API-Key: key-123" http://localhost:8000/v1/orders/ORD-1001
```

List a page of orders with optional filters:

| Parameter | Default | Rules |
|-----------|---------|-------|
| `status` | all orders | `CREATED` or `CANCELLED` |
| `limit` | `10` | between 1 and 100 |
| `offset` | `0` | 0 or greater |

```cmd
curl -i -H "X-API-Key: key-123" "http://localhost:8000/v1/orders?status=CREATED&limit=10&offset=0"
```

```json
[{"order_id": "ORD-1001", "status": "CREATED", "shipment_status": null, "total": "499.00"}]
```

`X-Total-Count` is the number of matching orders **before** pagination, so the
client can calculate page counts. Invalid values such as `limit=0` return `422`.

Cancel an order:

```cmd
curl -i -X DELETE -H "X-API-Key: key-123" http://localhost:8000/v1/orders/ORD-1001
```

`204 No Content` on success (empty body), `404` when the order does not exist,
and `409 Conflict` when the shipment is already in transit.

### Tracking

Fetches tracking information from all couriers at the same time:

```cmd
curl -i -H "X-API-Key: key-123" http://localhost:8000/v1/orders/ORD-1001/tracking
```

```json
{
  "order_id": "ORD-1001",
  "results": [
    {"courier": "swiftkart", "status": "IN_TRANSIT", "last_update": "2026-11-22T09:30:00Z"},
    {"courier": "dashline", "status": "OUT_FOR_DELIVERY", "last_update": "2026-11-22T09:30:00Z"}
  ],
  "errors": [{"courier": "bluepost", "reason": "timeout after 2.0s"}],
  "partial": true
}
```

- `X-Partial-Result: true` when at least one courier failed, `false` when all
  responded.
- `404` when the order does not exist.
- `502` with code `COURIER_UNAVAILABLE` when no courier could be reached.

Requires the [fake courier server](#fake-courier-server) at `127.0.0.1:9000`.

## Orders, storage and validation

### In-memory repository

Orders live in a Python dictionary in `repository.py`, separate from the routes.
Storage is temporary: a restart starts with an empty dictionary and the first
generated ID is `ORD-1001`. No database, Redis or persistent storage is used.

Order creation:

1. FastAPI validates the body with `OrderCreate`.
2. The repository calculates the total from the items using `Decimal`.
3. A sequential ID such as `ORD-1001` is assigned and the order is stored as
   `CREATED`.
4. The API returns `201 Created`, the public fields and a `Location` header.

New orders start as `CREATED`; cancelling changes the status to `CANCELLED`.
The repository also keeps an internal shipment-in-transit flag. When it is set,
cancellation is refused with `409 Conflict`.

Endpoints use `response_model=OrderResponse`, which exposes `order_id`,
`status`, `shipment_status` and `total`. Customer details, address, items,
payment mode and the internal shipment flag stay internal. `shipment_status`
is `null` until a verified courier webhook updates the shipment. Response
models also document the shape in Swagger UI and guarantee that responses
match it.

### Pydantic validation

Pydantic checks incoming data against model rules before route logic runs.

| Model | Purpose | Main rules |
|-------|---------|------------|
| `Address` | Delivery address | `line1` 3–120 characters, `city` at least 2 characters, `pincode` matches `^[1-9][0-9]{5}$` |
| `OrderItem` | One product line | `sku` text, `qty` 1–20, `unit_price` a positive `Decimal` with at most 2 decimal places |
| `OrderCreate` | New order body | `customer_name` 2–60 characters, `phone` matches `^[6-9][0-9]{9}$`, at least one item, `payment_mode` is `PREPAID` or `COD` |

Money uses `Decimal` so values such as `249.50` stay exact and no
floating-point rounding errors are introduced.

An `OrderCreate` validator calculates the total with
`sum(item.qty * item.unit_price for item in items)` and applies the payment
rules:

- **COD:** `cod_amount` is required and must equal the calculated total.
- **PREPAID:** `cod_amount` must be absent. Sending `null` explicitly is also
  rejected.

These requests are rejected with `422 Unprocessable Entity`: invalid phone or
pincode, empty `items`, `qty` outside 1–20, a price that is not positive or has
more than two decimal places, a missing/wrong `cod_amount` for COD, or any
`cod_amount` for PREPAID. The `422` body lists each failing field and reason, and
the route logic is not called.

## Async courier fan-out

`couriers.py` calls `swiftkart`, `dashline` and `bluepost` concurrently:

- **`asyncio.gather`** overlaps the three calls, so the endpoint takes roughly
  as long as the slowest courier instead of the sum of all delays.
- **`return_exceptions=True`** collects an unexpected error as a failure without
  cancelling the other results.
- **`asyncio.Semaphore`** caps concurrent calls. The limit is
  `MAX_CONCURRENT_CALLS` in `couriers.py` (`10`).
- **One shared `httpx.AsyncClient`** is created in the lifespan handler, closed
  on shutdown and injected with `Depends`, so connections are reused.
- **Timeouts** come from `COURIER_TIMEOUT_SECONDS` and apply to every request.
  Timeouts are reported as `timeout after 2.0s`; other HTTP problems as
  `courier request failed`.

With the simulated delays SwiftKart `0.6 s`, DashLine `0.7 s` and BluePost
`0.5 s`, a sequential run takes about 1.8 seconds while a concurrent run takes
about 0.7 seconds (the slowest courier). These are calculated examples: a
development observation of about `0.75 s` for one concurrent request was not
recorded with a documented machine or method, so it is illustrative rather than
a reproducible benchmark.

## Fake courier server

`tracking_api/fake_couriers/app.py` is a separate FastAPI app that simulates the
three couriers. `GET /health` confirms that it is running, and
`GET /{courier}/track/{order_id}` returns a tracking payload after an artificial
delay. Unknown courier names return `404`.

| Variable | Default | Description |
|----------|---------|-------------|
| `FAKE_COURIER_DELAY_SECONDS` | _(unset)_ | Global delay; overrides the per-courier values |
| `FAKE_COURIER_SWIFTKART_DELAY_SECONDS` | `0.6` | SwiftKart delay |
| `FAKE_COURIER_DASHLINE_DELAY_SECONDS` | `0.7` | DashLine delay |
| `FAKE_COURIER_BLUEPOST_DELAY_SECONDS` | `0.5` | BluePost delay |
| `FAKE_COURIER_FAILURE_RATE` | `0.0` | Probability from `0.0` to `1.0` that a request returns `503` |

Set `FAKE_COURIER_FAILURE_RATE=1.0` before starting the server to make every
courier return `503`, which exercises the `COURIER_UNAVAILABLE` response.

### Blocking, threaded and async demos

These routes are separate from the production tracking endpoint and call the
fake courier server directly:

| Route | What it demonstrates |
|-------|----------------------|
| `GET /demo/blocking/{order_id}` | `requests.get` inside an `async def`, blocking the event loop |
| `GET /demo/to-thread/{order_id}` | The same blocking calls with `asyncio.to_thread` and `asyncio.gather` |
| `GET /demo/async/{order_id}` | The shared `httpx.AsyncClient`, as used by the tracking endpoint |

```cmd
curl -s http://localhost:8000/demo/async/ORD-1001
```

With the default delays, blocking takes about `1.8 s` (`0.6 + 0.7 + 0.5`) while
the threaded and async demos take about `0.7 s`. These are reference values, not
controlled benchmarks.

The blocking demo blocks the whole service, not only its own request. During
development, 20 concurrent tracking calls produced these recorded observations:

| Mode | `/health` latency during the calls |
|------|-----------------------------------:|
| Blocking | about `37 s` (event loop blocked) |
| `asyncio.to_thread` | p95 `~87 ms` |
| Async (`httpx`) | p95 `~247 ms` |

Hardware and measurement details were not recorded, and the workloads are not
equivalent (three sequential calls versus overlapping calls), so these figures
describe the demos rather than a like-for-like benchmark. The blocking demo uses
`requests` only to illustrate the problem; no `/v1` route uses it.

## Signed courier webhooks

A webhook is an HTTP callback: the courier sends a `POST` request when a
shipment is picked up, moves in transit, goes out for delivery or is delivered,
instead of the store polling every courier.

### Why signatures are required

The webhook URL is reachable by other clients, so anyone could send a fake
"delivered" event. Every event is therefore signed:

- The courier signs the exact raw body with HMAC-SHA256 and sends the digest in
  `X-Signature`.
- The API recalculates it with `WEBHOOK_SECRET` and compares both values with
  `hmac.compare_digest`.
- A missing or invalid signature is rejected with `401` before the body is
  parsed, so an unverified event can never update an order.

The secret is never returned or logged, and the endpoint also requires
`X-API-Key` like every other `/v1` route.

### Endpoint, headers and signing

| Header | Required | Value |
|--------|----------|-------|
| `X-API-Key` | yes | One of the configured API keys |
| `X-Signature` | yes | `sha256=<64 hex characters>` |
| `Content-Type` | recommended | `application/json` |

The signature is the hexadecimal HMAC-SHA256 of the exact request-body bytes,
using `WEBHOOK_SECRET` as the key:

```python
signature = "sha256=" + hmac.new(
    WEBHOOK_SECRET.encode("utf-8"), raw_body, hashlib.sha256
).hexdigest()
```

Whitespace and field order matter: the header must be calculated from the exact
bytes that are sent. Re-encoding the JSON can invalidate the signature.

Send the event with the digest:

```cmd
curl -i -X POST http://localhost:8000/v1/webhooks/courier -H "Content-Type: application/json" -H "X-API-Key: key-123" -H "X-Signature: sha256=<hex_digest>" --data-binary @event.json
```

A new event returns `202` with `{"accepted": true}`; a repeat returns `202` with
`{"accepted": true, "duplicate": true}`. A missing or invalid API key or
signature returns `401`, and an invalid body returns `422`.

### Payload and responses

```json
{
  "event_id": "evt-501",
  "awb": "FS123456789",
  "status": "DELIVERED",
  "occurred_at": "2026-11-23T14:20:00Z"
}
```

| Field | Rules |
|-------|-------|
| `event_id` | Non-empty string, at most 128 characters; identifies the event |
| `awb` | Non-empty string, at most 64 characters; shipment tracking number |
| `status` | `PICKED_UP`, `IN_TRANSIT`, `OUT_FOR_DELIVERY` or `DELIVERED` |
| `occurred_at` | ISO 8601 timestamp parsed as a `datetime` |

| Situation | Status | Body |
|-----------|--------|------|
| New event accepted | `202` | `{"accepted": true}` |
| Duplicate event ignored | `202` | `{"accepted": true, "duplicate": true}` |
| Missing or invalid `X-Signature` | `401` | Error code `INVALID_SIGNATURE` |
| Missing or incorrect `X-API-Key` | `401` | Error code `UNAUTHORIZED` |
| Invalid JSON, missing field or unknown status | `422` | Error code `VALIDATION_ERROR` |

### Background processing and duplicates

The endpoint uses FastAPI `BackgroundTasks`:

1. Read the raw body and verify `X-Signature` over those exact bytes.
2. Validate the body with `WebhookEvent`.
3. Reserve the `event_id` in an in-memory event store.
4. Schedule `process_courier_event` as a background task.
5. Return `202 Accepted` immediately.

The order update happens after the response. It stores the latest courier status
in the public `shipment_status` field on the matching order and updates the
internal shipment-in-transit flag; `status` still reflects only whether the
order is `CREATED` or `CANCELLED`. If the order is missing or processing fails,
the failure is logged and the server keeps running. A background task never
sends a second HTTP response.

Accepted event IDs are stored in an in-memory `ProcessedEventStore`. The ID is
reserved under a `threading.Lock` before the background task is scheduled, so
two requests with the same `event_id` cannot both schedule work. A duplicate
still receives `202 Accepted` with `"duplicate": true`. Event tracking is
separate from the order repository; no database or Redis is used.

### Manual webhook verification

Start the API with a known development secret:

```cmd
set API_KEYS=key-123
set WEBHOOK_SECRET=local-test-secret
uvicorn tracking_api.main:app --reload
```

Create an order as shown in [Create an order](#create-an-order) and note its ID,
for example `ORD-1001`. Save the exact event body without a trailing newline and
sign it:

```cmd
python -c "open('event.json','wb').write(b'{\"event_id\":\"evt-501\",\"awb\":\"ORD-1001\",\"status\":\"DELIVERED\",\"occurred_at\":\"2026-11-23T14:20:00Z\"}')"
python -c "import hashlib,hmac,pathlib; body=pathlib.Path('event.json').read_bytes(); print('sha256='+hmac.new(b'local-test-secret',body,hashlib.sha256).hexdigest())"
```

Use the printed signature in place of `<hex_digest>` above. Repeating the same
body returns a duplicate; removing `X-Signature`, changing one body character or
using the wrong secret returns `401`.

The repository matches `awb` against the order ID because orders do not store a
separate AWB field; an unknown AWB is accepted with `202` but only a warning is
logged.

### Limitations

- The processed-event store is in memory, so idempotency history is lost on
  restart and a replayed event can be processed again.
- Background tasks run in the API process. Shutdown can lose accepted work, and
  there is no retry queue.
- An event ID is reserved on acceptance. If its background update fails,
  retrying that ID is treated as a duplicate.
- Orders have no separate AWB field, so `awb` is matched against `order_id`.
- `occurred_at` is validated as a timestamp but not checked for freshness;
  duplicate protection is based on `event_id`.

## Request tracing and logging

Every response, including errors, contains `X-Request-ID` (the trace ID) and
`X-Process-Time-ms` (elapsed processing time in milliseconds).

An incoming `X-Request-ID` is kept only when it contains 1–128 characters from
`A–Z`, `a–z`, `0–9`, dot, underscore, colon or hyphen. Missing or invalid values
are replaced with a generated ID such as `req-7f3a91`.

The ID is stored in a `contextvars.ContextVar` for the lifetime of the request
and reset afterwards. This makes it available to middleware, route handlers,
courier calls, webhook processing, logging and error handlers without passing it
through every function. Work outside a request uses the fallback ID `-`.

Processing time uses `time.perf_counter()`, a monotonic timer, so clock changes
do not affect it. The `error.request_id` field always matches the `X-Request-ID`
header; a response may carry `X-Request-ID: req-7f3a91` and
`X-Process-Time-ms: 4.12`.

`logging_config.py` installs one request-aware handler. A logging filter reads
the current request ID and adds it to every record:

```text
2026-11-22 10:15:02 INFO req-7f3a91 GET /v1/orders/ORD-1001 200 4ms
```

The same format covers order requests, courier calls, webhook background work
and errors. The handler is added only once, even if `create_app()` runs more than
once. API keys, webhook secrets and signatures are never logged. The container
command passes `--no-access-log` to Uvicorn so each request is logged once by the
middleware.

## Error responses

Every failure uses the same JSON structure. `details` is included only when it
helps explain the problem.

```json
{"error": {"code": "ERROR_CODE", "message": "Human-readable error message", "request_id": "req-example"}}
```

| HTTP status | Code | Meaning |
|-------------|------|---------|
| `401` | `UNAUTHORIZED` | API key is missing or incorrect |
| `401` | `INVALID_SIGNATURE` | Webhook signature is missing or invalid |
| `404` | `ORDER_NOT_FOUND` | The requested order does not exist |
| `404` | `NOT_FOUND` | The requested route does not exist |
| `409` | `INVALID_ORDER_STATE` | The order cannot be changed in its current state |
| `422` | `VALIDATION_ERROR` | Request body or query parameters are invalid |
| `500` | `INTERNAL` | An unexpected server error occurred |
| `502` | `COURIER_UNAVAILABLE` | No courier could provide tracking information |
| `503` | `SERVICE_UNAVAILABLE` | An essential resource is not ready |

Validation error example (`422`):

```json
{"error": {"code": "VALIDATION_ERROR", "message": "Request validation failed", "details": [{"field": "phone", "issue": "String should match pattern '^[6-9][0-9]{9}$'"}], "request_id": "req-7f3a91"}}
```

Unexpected exceptions are logged on the server with their traceback. The client
only receives the generic `500 INTERNAL` response, so stack traces and internal
messages are never exposed.

## API documentation

FastAPI generates the OpenAPI schema at `http://localhost:8000/openapi.json` and
interactive Swagger UI at `http://localhost:8000/docs`. Swagger UI documents the
nullable `shipment_status` field in order responses and shows an editable JSON
request body, example payload and required `X-Signature` header for the signed
webhook endpoint.

## Docker

The root `Dockerfile` builds a Python 3.12 slim image, installs the application,
creates a dedicated `app` user and runs Uvicorn as that non-root user on port
`8000` without `--reload`. Build and run it with configuration passed at runtime;
secrets are never baked into the image:

```cmd
docker build -t order-tracking-api:1.0.0 .
docker run --rm -p 8000:8000 -e API_KEYS=key-123 -e WEBHOOK_SECRET=local-test-secret order-tracking-api:1.0.0
```

Use `--env-file .env` instead of `-e` to load local variables. Then check the
public endpoints (`200` expected); protected `/v1` routes still need
`X-API-Key`:

```cmd
curl -i http://localhost:8000/health
curl -i http://localhost:8000/ready
```

### Non-root execution

The image switches to the `app` user with `USER app`;
`docker run --rm --entrypoint id order-tracking-api:1.0.0` shows the unprivileged
user rather than `root`.

`.dockerignore` keeps `.git`, `.venv`, `.env`, caches and other local files out
of the build context. Configuration stays environment-based through `API_KEYS`,
`WEBHOOK_SECRET` and `COURIER_TIMEOUT_SECONDS`.

The tracking endpoint calls the fake courier server at `127.0.0.1:9000`. Inside a
container that address refers to the container itself, so tracking needs a
reachable companion server; the image does not start the fake courier server.

## Development tools

Run `ruff check .` for linting, `black .` for formatting (line length 88) and
`mypy` for static type checking.
