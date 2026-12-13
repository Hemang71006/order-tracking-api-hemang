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
| M1 | Minimal FastAPI service | Planned |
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

Implementation is in progress. Only the work described for the milestones above
has been completed; anything listed as planned is not available yet.
