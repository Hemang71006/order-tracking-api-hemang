# Unified Order Tracking API

A REST API built with **FastAPI** that lets an online store track its orders
with multiple courier partners from a single service.

## Overview

Online stores often work with more than one courier company. Every courier has
its own tracking page and its own way of reporting updates, which makes it hard
for store staff to follow every parcel in one place. The Unified Order Tracking
API provides one consistent interface for order and delivery information.

## Business context

An e-commerce store ships hundreds of orders per day using several courier
partners. Checking each courier's website separately is slow and error-prone.
A single API allows the store to:

- keep order and tracking details in one place,
- follow the delivery status of every order consistently,
- give customer support staff a reliable source of tracking information.

## Current scope

The service provides a health endpoint, order endpoints for creating,
retrieving, listing and cancelling orders, and a tracking endpoint that queries
all courier partners concurrently. A separate fake courier server simulates the
three partners for local development, together with demo routes that compare
blocking, threaded and async outbound calls. Order request bodies are validated
with Pydantic models and orders are stored in memory. Configuration is loaded
from environment variables, every `/v1` route requires an API key, and all
failures use one JSON error format with a request ID. The OpenAPI schema and
Swagger UI are generated automatically by FastAPI.

## Technology stack

| Technology | Purpose |
|------------|---------|
| Python | Programming language (3.10 or newer) |
| FastAPI | Web framework for building the API |
| Pydantic | Data validation and settings management |
| pydantic-settings | Loading configuration from environment variables |
| Uvicorn | ASGI server used to run the application |
| HTTPX | HTTP client for service-to-service calls |
| requests | Blocking HTTP client, used only in the demo routes |

## Project structure

```text
order-tracking-api-hemang/
├── src/
│   └── tracking_api/
│       ├── __init__.py
│       ├── config.py        # Settings loaded from environment variables
│       ├── couriers.py      # Async courier tracking gateway
│       ├── deps.py          # Shared dependencies (repository, API key, HTTP client)
│       ├── errors.py        # Domain exceptions and error handlers
│       ├── fake_couriers/
│       │   ├── __init__.py
│       │   └── app.py       # Fake courier server used for demos
│       ├── main.py          # FastAPI app factory, health check and order routes
│       ├── middleware.py    # Request ID middleware
│       ├── models.py        # Pydantic request and response models
│       └── repository.py    # In-memory order storage
├── .env.example             # Example environment configuration
├── .gitignore
├── pyproject.toml           # Project metadata and tool configuration
├── README.md
└── requirements-dev.txt     # Development tools
```

The virtual environment folder (`.venv/`) is created locally during setup and
is excluded from version control.

## Getting started

### Prerequisites

- Python 3.10 or newer
- A command prompt opened in the project folder

### 1. Create and activate a virtual environment (Windows)

```cmd
py -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

Install the project in editable mode so the `tracking_api` package can be
imported from the project root, then install the development tools:

```cmd
python -m pip install -e .
python -m pip install -r requirements-dev.txt
```

### 3. Create a local environment file

Copy the example configuration and adjust the values if needed:

```cmd
copy .env.example .env
```

The `.env` file is ignored by Git. See [Configuration and API keys](#configuration-and-api-keys)
for the available variables.

### 4. Start the development server

```cmd
uvicorn tracking_api.main:app --reload
```

The `--reload` flag restarts the server automatically when source files change.
The API is available at `http://localhost:8000`.

### 5. Start the fake courier server (second terminal)

The tracking endpoint calls three local courier services. Start the fake
courier server in a separate terminal and leave it running:

```cmd
uvicorn tracking_api.fake_couriers.app:app --port 9000
```

It listens on `http://localhost:9000`, which is the address used by
`couriers.py`. See [Fake courier server](#fake-courier-server) for its settings.

## API endpoints

All `/v1` endpoints require a valid API key in the `X-API-Key` request header.
The `/health` endpoint is public and does not need a key.

```cmd
curl -i -H "X-API-Key: key-123" http://localhost:8000/v1/orders
```

Requests with a missing or incorrect key receive `401 Unauthorized`.

### `GET /health`

Confirms that the service is running and returns its version.

```cmd
curl -i http://localhost:8000/health
```

Response (`200 OK`):

```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

### `POST /v1/orders`

Creates a new order after validating the request body.

Example request body (`order.json`):

```json
{
  "customer_name": "Asha",
  "phone": "9876543210",
  "address": {
    "line1": "12 Anna Salai",
    "city": "Chennai",
    "pincode": "600002"
  },
  "items": [
    {
      "sku": "SKU-1",
      "qty": 2,
      "unit_price": "249.50"
    }
  ],
  "payment_mode": "COD",
  "cod_amount": "499.00"
}
```

Send it with:

```cmd
curl -i -X POST http://localhost:8000/v1/orders -H "Content-Type: application/json" -H "X-API-Key: key-123" -d @order.json
```

Successful response (`201 Created`):

```http
HTTP/1.1 201 Created
Location: /v1/orders/ORD-1001
```

```json
{
  "order_id": "ORD-1001",
  "status": "CREATED",
  "total": "499.00"
}
```

The `Location` header contains the URL of the new order, so the client can
fetch it directly with the next endpoint.

### `GET /v1/orders/{order_id}`

Returns one order by its ID.

```cmd
curl -i -H "X-API-Key: key-123" http://localhost:8000/v1/orders/ORD-1001
```

- `200 OK` when the order exists.
- `404 Not Found` when no order has that ID.

### `GET /v1/orders`

Returns a page of orders. Optional query parameters:

| Parameter | Default | Rules |
|-----------|---------|-------|
| `status` | all orders | `CREATED` or `CANCELLED` |
| `limit` | `10` | between 1 and 100 |
| `offset` | `0` | 0 or greater |

```cmd
curl -i -H "X-API-Key: key-123" "http://localhost:8000/v1/orders?status=CREATED&limit=10&offset=0"
```

Example response (`200 OK`):

```http
HTTP/1.1 200 OK
X-Total-Count: 1
```

```json
[
  {
    "order_id": "ORD-1001",
    "status": "CREATED",
    "total": "499.00"
  }
]
```

`X-Total-Count` is the total number of orders that match the filter **before**
pagination is applied, so the client can calculate how many pages exist.

Invalid pagination values (for example `limit=0`) return `422 Unprocessable
Entity`.

### `DELETE /v1/orders/{order_id}`

Cancels an order.

```cmd
curl -i -X DELETE -H "X-API-Key: key-123" http://localhost:8000/v1/orders/ORD-1001
```

- `204 No Content` on success, with an empty response body.
- `404 Not Found` when the order does not exist.
- `409 Conflict` when the order already has a shipment in transit.

### `GET /v1/orders/{order_id}/tracking`

Fetches tracking information from all courier partners at the same time.

```cmd
curl -i -H "X-API-Key: key-123" http://localhost:8000/v1/orders/ORD-1001/tracking
```

Example response (`200 OK`):

```json
{
  "order_id": "ORD-1001",
  "results": [
    {
      "courier": "swiftkart",
      "status": "IN_TRANSIT",
      "last_update": "2026-11-22T09:30:00Z"
    },
    {
      "courier": "dashline",
      "status": "OUT_FOR_DELIVERY",
      "last_update": "2026-11-22T09:30:00Z"
    }
  ],
  "errors": [
    {
      "courier": "bluepost",
      "reason": "timeout after 2.0s"
    }
  ],
  "partial": true
}
```

- `X-Partial-Result: true` when at least one courier failed.
- `X-Partial-Result: false` when every courier responded successfully.
- `404` when the order does not exist.
- `502` with error code `COURIER_UNAVAILABLE` when no courier could be reached.

The courier services are expected at `http://127.0.0.1:9000`; how to start them
is described in the [fake courier server](#fake-courier-server) section.

### HTTP status codes

| Method and path | Success | Errors |
|-----------------|---------|--------|
| `GET /health` | `200` | - |
| `POST /v1/orders` | `201` + `Location` | `401`, `422` |
| `GET /v1/orders/{order_id}` | `200` | `401`, `404` |
| `GET /v1/orders/{order_id}/tracking` | `200` + `X-Partial-Result` | `401`, `404`, `502` |
| `GET /v1/orders` | `200` + `X-Total-Count` | `401`, `422` |
| `DELETE /v1/orders/{order_id}` | `204` | `401`, `404`, `409` |

All `/v1` routes return `401 Unauthorized` when the `X-API-Key` header is
missing or does not match a configured key.

## Async courier fan-out

`couriers.py` calls the three courier services (`swiftkart`, `dashline` and
`bluepost`) at the same time instead of one after another.

- **`asyncio.gather`** runs all three HTTP requests concurrently, so the
  endpoint finishes in roughly the time of the slowest courier instead of the
  sum of all courier delays.
- **`return_exceptions=True`** ensures that an unexpected error from one
  courier is collected as a failure and does not cancel the other results.
- **`asyncio.Semaphore`** caps how many courier calls may run at once. The limit
  is `MAX_CONCURRENT_CALLS` in `couriers.py` (default 10).
- **One shared `httpx.AsyncClient`** is created in the lifespan handler when the
  application starts and closed when it stops. It is injected with `Depends`
  and reused for every request, so connections are not recreated per call.
- **Timeouts** come from `COURIER_TIMEOUT_SECONDS` and are applied to every
  outbound request. A timeout is reported separately as
  `timeout after 2.0s`, while other HTTP problems are reported as
  `courier request failed`.

Expected and observed timing with the simulated delays SwiftKart `0.6 s`,
DashLine `0.7 s` and BluePost `0.5 s`:

| Execution style | Approximate duration |
|-----------------|---------------------:|
| Sequential | 1.8 seconds (expected sum) |
| Concurrent | 0.7 seconds (expected slowest courier) |

On this machine, one measured concurrent request took about `0.75 s`, which is
close to the expected value. The sequential value above is calculated from the
simulated delays, not measured.

## Fake courier server

`tracking_api/fake_couriers/app.py` is a separate FastAPI application that
simulates the three courier partners. It is intentionally isolated from the
production routes:

- `GET /health` confirms that the fake server is running.
- `GET /{courier}/track/{order_id}` returns a tracking payload after an
  artificial delay. Unknown courier names return `404`.

Delays and failures are controlled with environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `FAKE_COURIER_DELAY_SECONDS` | _(unset)_ | Global delay for every courier; overrides the per-courier values when set |
| `FAKE_COURIER_SWIFTKART_DELAY_SECONDS` | `0.6` | Delay for SwiftKart |
| `FAKE_COURIER_DASHLINE_DELAY_SECONDS` | `0.7` | Delay for DashLine |
| `FAKE_COURIER_BLUEPOST_DELAY_SECONDS` | `0.5` | Delay for BluePost |
| `FAKE_COURIER_FAILURE_RATE` | `0.0` | Probability from `0.0` to `1.0` that a request returns `503` |

For example, start it with a short global delay or with failures switched on:

```cmd
set FAKE_COURIER_DELAY_SECONDS=0.1
uvicorn tracking_api.fake_couriers.app:app --port 9000
```

```cmd
set FAKE_COURIER_FAILURE_RATE=0.5
uvicorn tracking_api.fake_couriers.app:app --port 9000
```

A failure rate of `1.0` makes every courier return `503`, which is useful for
checking the `COURIER_UNAVAILABLE` response of the tracking endpoint.

### Async comparison demos

The demo routes exist only to compare blocking and non-blocking outbound calls.
They are separate from the production tracking endpoint and call the fake
courier server directly:

| Route | What it demonstrates |
|-------|----------------------|
| `GET /demo/blocking/{order_id}` | Calls `requests.get` inside an `async def`, which blocks the event loop |
| `GET /demo/to-thread/{order_id}` | Runs the same blocking calls with `asyncio.to_thread` and `asyncio.gather` |
| `GET /demo/async/{order_id}` | Uses the shared `httpx.AsyncClient`, the same approach as the production endpoint |

```cmd
curl -s http://localhost:8000/demo/async/ORD-1001
```

With the default delays, one request is expected to take:

- **Blocking:** about `1.8 s`, because the delays are added together
  (`0.6 + 0.7 + 0.5`).
- **Threaded or async:** about `0.7 s`, limited by the slowest courier.

These single-request numbers were confirmed by measurement.

### Load behaviour

The blocking demo blocks the whole server process, not only its own request. To
show the effect, send 20 tracking requests at the same time and measure
`/health` while they are still running. The following values were observed on
this machine with the default delays:

| Mode | `/health` latency during 20 concurrent tracking calls |
|------|------------------------------------------------------:|
| Blocking | about `37 s` (the event loop was blocked) |
| `asyncio.to_thread` | p95 `~87 ms` |
| Async (`httpx`) | p95 `~247 ms` |

The blocking figure follows directly from the synchronous `requests` call: while
it runs, no other request can be handled. The threaded and async modes stay in
the milliseconds-to-small-hundreds-of-milliseconds range, so the server keeps
responding. Exact timings depend on the machine and are not guaranteed.

> The blocking demo uses `requests` only to illustrate the problem. Production
> code uses `httpx.AsyncClient`; no `/v1` route uses `requests`.

## Error responses

Every failure uses the same JSON structure. The `details` list is included only
when it helps explain the problem (for example, validation errors).

```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable error message",
    "details": [],
    "request_id": "req-example"
  }
}
```

### Error codes

| HTTP status | Code | Meaning |
|-------------|------|---------|
| `401` | `UNAUTHORIZED` | API key is missing or incorrect |
| `404` | `ORDER_NOT_FOUND` | The requested order does not exist |
| `404` | `NOT_FOUND` | The requested route does not exist |
| `409` | `INVALID_ORDER_STATE` | The order cannot be changed in its current state |
| `422` | `VALIDATION_ERROR` | The request body or query parameters are invalid |
| `500` | `INTERNAL` | An unexpected server error occurred |
| `502` | `COURIER_UNAVAILABLE` | No courier could provide tracking information |

### Request IDs

Every response, including successful ones, contains an `X-Request-ID` header.
The middleware in `middleware.py` keeps an incoming `X-Request-ID` header when
the client supplies one, otherwise it generates an ID such as `req-7f3a91`. The
same ID appears in the response header and in the error JSON, which makes it
easy to correlate a client error with server logs.

### Examples

Validation error (`422`):

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": [
      {
        "field": "phone",
        "issue": "String should match pattern '^[6-9][0-9]{9}$'"
      }
    ],
    "request_id": "req-7f3a91"
  }
}
```

Order not found (`404`):

```json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order ORD-9999 not found",
    "request_id": "req-81bc02"
  }
}
```

Invalid order state (`409`):

```json
{
  "error": {
    "code": "INVALID_ORDER_STATE",
    "message": "Order cannot be cancelled in its current state",
    "request_id": "req-example"
  }
}
```

Authentication error (`401`):

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "Invalid or missing API key",
    "request_id": "req-c19d44"
  }
}
```

Unexpected error (`500`):

```json
{
  "error": {
    "code": "INTERNAL",
    "message": "Internal server error",
    "request_id": "req-c19d44"
  }
}
```

### Unexpected exceptions

Unexpected exceptions are logged on the server with their traceback. The client
only receives the generic `INTERNAL` response shown above, so stack traces and
internal exception messages are never exposed.

## Order storage and API responses

### In-memory repository

Orders are kept in a Python dictionary inside `repository.py`. The repository
is separate from the FastAPI routes and provides methods to create, find, list
and cancel orders. This storage is temporary: every restart of the server
starts with an empty dictionary and the first generated order is `ORD-1001`.
No database is used at this stage.

### Order creation flow

1. FastAPI validates the request body with the `OrderCreate` model.
2. The repository calculates the total from the items using `Decimal`.
3. A sequential order ID such as `ORD-1001` is assigned.
4. The order status is set to `CREATED` and the order is stored.
5. The API returns `201 Created` with the public order details and a
   `Location` header.

### Order statuses and cancellation

New orders start as `CREATED`. Cancelling an order changes its status to
`CANCELLED`. The repository also tracks an internal "shipment in transit" flag;
when it is set for an order, cancellation is refused with `409 Conflict`
because the parcel has already left the warehouse.

### Response models

Endpoints declare `response_model=OrderResponse`. This model exposes only the
public fields `order_id`, `status` and `total`. Internal information stored in
the repository, such as customer details, address, items, payment mode and the
shipment flag, is never included in API responses. Declaring a response model
also documents the response shape in Swagger UI and guarantees that the actual
response matches it.

## Order request validation

### What is Pydantic?

Pydantic is a Python library for validating data. A model class describes the
expected fields and their rules, and Pydantic checks incoming data against those
rules. FastAPI uses Pydantic models to validate request bodies.

### Why request validation is needed

Without validation, malformed data can reach business logic and storage, where
it causes confusing errors or corrupted records. Rejecting bad input at the API
boundary is the standard industry practice: invalid data is stopped before any
business logic or database operation runs, and the caller receives a clear
error explaining what is wrong.

### Models

| Model | Purpose | Main rules |
|-------|---------|------------|
| `Address` | Delivery address | `line1` 3–120 characters, `city` at least 2 characters, `pincode` must match `^[1-9][0-9]{5}$` |
| `OrderItem` | One product line | `sku` text, `qty` 1–20, `unit_price` a positive `Decimal` with at most 2 decimal places |
| `OrderCreate` | Request body for a new order | `customer_name` 2–60 characters, `phone` must match `^[6-9][0-9]{9}$`, at least one item, `payment_mode` is `PREPAID` or `COD` |

Decimal values are used for money so that amounts such as `249.50` stay exact
and no floating-point rounding errors are introduced.

### COD and PREPAID validation

`OrderCreate` has a Pydantic `model_validator` that runs after the fields are
validated. It calculates the order total with:

```python
total = sum(item.qty * item.unit_price for item in items)
```

Then it applies the payment rules:

- **COD:** `cod_amount` must be supplied and must equal the calculated total.
- **PREPAID:** `cod_amount` must not be supplied at all. Sending `null`
  explicitly is also rejected, because the field should be absent.

### Valid example request

```json
{
  "customer_name": "Asha",
  "phone": "9876543210",
  "address": {
    "line1": "12 Anna Salai",
    "city": "Chennai",
    "pincode": "600002"
  },
  "items": [
    {
      "sku": "SKU-1",
      "qty": 2,
      "unit_price": "249.50"
    }
  ],
  "payment_mode": "COD",
  "cod_amount": "499.00"
}
```

### Invalid examples

These requests are rejected by the models:

- **Invalid phone** – `"phone": "1234567890"` (must start with 6–9 and have 10 digits).
- **Invalid pincode** – `"pincode": "012345"` (must start with 1–9 and have 6 digits).
- **Empty items** – `"items": []` (at least one item is required).
- **Wrong quantity** – `"qty": 0` or `"qty": 21` (allowed range is 1–20).
- **Wrong price** – `"unit_price": "0"` or `"unit_price": "10.001"` (positive, at most 2 decimal places).
- **Missing or wrong COD amount** – a COD order without `cod_amount`, or with an amount that does not equal the total.
- **COD amount on PREPAID** – a PREPAID order that includes `cod_amount`.

### HTTP 422 responses

FastAPI validates request bodies against these Pydantic models automatically.
When the data is invalid, FastAPI does not call the route logic; it returns
HTTP `422 Unprocessable Entity` with a JSON body describing each problem, so
clients can see exactly which field failed and why.

## API documentation

FastAPI generates API documentation directly from the application code, so the
documentation always matches the implemented endpoints.

### OpenAPI

OpenAPI is a standard, machine-readable format that describes an API: its
endpoints, HTTP methods, parameters, request bodies and responses. FastAPI
produces this schema automatically.

- Schema: `http://localhost:8000/openapi.json`

### Swagger UI

Swagger UI presents the OpenAPI schema as an interactive web page. Endpoints
can be inspected and called directly from the browser, without extra tools.

- Interactive documentation: `http://localhost:8000/docs`

## Configuration and API keys

Settings are loaded from environment variables using `pydantic-settings`. The
application also reads a local `.env` file when one is present. Copy the example
file once and edit the values:

```cmd
copy .env.example .env
```

The `.env` file is ignored by Git and must never contain real secrets.

| Variable | Default | Description |
|----------|---------|-------------|
| `API_KEYS` | `key-123` | Comma-separated list of accepted API keys |
| `COURIER_TIMEOUT_SECONDS` | `2.0` | Timeout for each outgoing courier request (must be greater than 0) |
| `WEBHOOK_SECRET` | `development-secret-change-me` | Shared secret for future courier webhooks |

`API_KEYS` is split on commas, so `API_KEYS=key-123,key-456` accepts both keys.
Empty or invalid values stop the application at startup with a clear validation
error instead of running with unsafe configuration.

The fake courier server reads its own `FAKE_COURIER_*` variables; they are
described in the [fake courier server](#fake-courier-server) section and are
ignored by the main application.

### API key authentication

Every `/v1` endpoint requires the `X-API-Key` header. The key is checked by a
reusable FastAPI dependency, so individual route functions never repeat the
authentication code. `/health` is intentionally public.

Successful request:

```cmd
curl -i -H "X-API-Key: key-123" http://localhost:8000/v1/orders
```

Missing key:

```cmd
curl -i http://localhost:8000/v1/orders
```

```http
HTTP/1.1 401 Unauthorized
```

Incorrect key:

```cmd
curl -i -H "X-API-Key: wrong-key" http://localhost:8000/v1/orders
```

```http
HTTP/1.1 401 Unauthorized
```

Error responses never include the configured keys.

## Development tooling

The project is configured for consistent code style and static checks:

```cmd
ruff check .
black .
mypy
```

- **Ruff** – fast linting
- **Black** – code formatting (line length 88)
- **mypy** – static type checking
