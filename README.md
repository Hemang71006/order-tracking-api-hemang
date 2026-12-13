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

The service currently provides a FastAPI application with a health endpoint
that reports the service status and version, plus validated Pydantic request
models for creating orders. The OpenAPI schema and Swagger UI are generated
automatically by FastAPI.

## Technology stack

| Technology | Purpose |
|------------|---------|
| Python | Programming language (3.10 or newer) |
| FastAPI | Web framework for building the API |
| Pydantic | Data validation and settings management |
| Uvicorn | ASGI server used to run the application |
| HTTPX | HTTP client for service-to-service calls |

## Project structure

```text
order-tracking-api-hemang/
├── src/
│   └── tracking_api/
│       ├── __init__.py
│       ├── main.py          # FastAPI application factory and /health endpoint
│       └── models.py        # Pydantic request models and validation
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

### 3. Start the development server

```cmd
uvicorn tracking_api.main:app --reload
```

The `--reload` flag restarts the server automatically when source files change.
The API is available at `http://localhost:8000`.

## API endpoints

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

## Order request validation (M2)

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

## Configuration

Copy `.env.example` to `.env` and adjust the values for your environment. The
`.env` file is ignored by Git and must never contain committed secrets.

| Variable | Description |
|----------|-------------|
| `APP_NAME` | Display name of the application |
| `APP_VERSION` | Application version |
| `DEBUG` | Enables or disables debug mode |
| `HOST` | Host address for the server |
| `PORT` | Port for the server |
| `LOG_LEVEL` | Logging verbosity |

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
