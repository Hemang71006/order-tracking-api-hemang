# Unified Order Tracking API

A simple REST API that lets an online store track its orders across multiple
courier partners from a single place.

## Project description

Online stores often ship orders with more than one courier company. Each courier
has its own website, its own tracking page and its own way of sending updates.
This API collects order and tracking information in one service, so the store
(and its customers) can follow every order in the same way.

## Business scenario

An e-commerce store ships hundreds of orders every day using several courier
partners. Staff currently open each courier's website to check where a parcel
is. The store wants one API that:

- stores orders placed by customers,
- links each order to a courier and a tracking number,
- receives status updates from couriers,
- returns the current status of an order on request.

## Main objectives

- Provide a clean REST API for creating and reading orders.
- Track the full history of status changes for every order.
- Accept status updates from courier partners through webhooks.
- Return clear, consistent JSON responses and error messages.
- Keep the code small, readable and easy for beginners to follow.
- Provide automatic, always up-to-date API documentation.

## Technology stack

- **Python** – programming language
- **FastAPI** – web framework for building the API
- **Pydantic** – data validation and settings management
- **Uvicorn** – ASGI server used to run the application
- **HTTPX** – HTTP client used for calling courier APIs

## Planned milestones

| Milestone | Title | Status |
|-----------|-------|--------|
| M1 | Minimal FastAPI service | Completed |
| M2 | Configuration and order data models | Planned |
| M3 | In-memory order repository and order endpoints | Planned |
| M4 | Courier integration and tracking events | Planned |
| M5 | Webhook handling for courier updates | Planned |
| M6 | Input validation and error handling | Planned |
| M7 | Pagination, filtering and search | Planned |
| M8 | Middleware for logging, request IDs and CORS | Planned |
| M9 | Automated tests and quality checks | Planned |
| M10 | Final documentation and project polish | Planned |

## Project status

Implementation is in progress. Only M1 is complete; anything listed as planned
is not available yet.

## M1 – Minimal FastAPI service

M1 adds the smallest working FastAPI application. It contains:

- an application factory function named `create_app()`,
- a module-level `app` object so Uvicorn can start the service,
- a single `GET /health` endpoint that reports the service status and version.

### Current project structure

```text
order-tracking-api-hemang/
├── src/
│   └── tracking_api/
│       ├── __init__.py
│       └── main.py
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements-dev.txt
```

The `.venv/` folder is created by the setup steps below and is ignored by Git.

## Setup on Windows

Open a command prompt in the project folder and run the following commands.

### 1. Create and activate a virtual environment

```cmd
py -m venv .venv
.venv\Scripts\activate
```

### 2. Install dependencies

Install the project in editable mode (required so that `tracking_api` can be
imported from the project root) and then the development tools:

```cmd
python -m pip install -e .
python -m pip install -r requirements-dev.txt
```

## Run the application

Start the development server from the project root:

```cmd
uvicorn tracking_api.main:app --reload
```

The `--reload` flag restarts the server automatically when the code changes.
The API is then available at `http://localhost:8000`.

## Health endpoint

Request:

```cmd
curl -i http://localhost:8000/health
```

Expected response (HTTP status `200 OK`):

```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

## Automatic API documentation

FastAPI creates documentation from the application code, so there is no need to
write it by hand.

### What is OpenAPI?

OpenAPI is a standard format that describes an API, including its endpoints,
HTTP methods, parameters, request bodies and responses. FastAPI generates this
description automatically.

The machine-readable schema is available at:

- `http://localhost:8000/openapi.json`

### What is Swagger UI?

Swagger UI displays the API documentation in an interactive browser interface.
We can inspect endpoints and execute API requests directly from the page.

Open it in a browser at:

- `http://localhost:8000/docs`

On that page the `GET /health` endpoint is listed, and the "Try it out" button
can be used to call it without any extra tools.

## Useful URLs

| URL | Purpose |
|-----|---------|
| `http://localhost:8000/health` | Health check endpoint |
| `http://localhost:8000/docs` | Interactive Swagger UI documentation |
| `http://localhost:8000/openapi.json` | OpenAPI schema |
