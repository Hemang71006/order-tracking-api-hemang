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

The service currently provides a minimal FastAPI application with a health
endpoint that reports the service status and version. The OpenAPI schema and
Swagger UI are generated automatically by FastAPI.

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
│       └── main.py          # FastAPI application factory and /health endpoint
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
