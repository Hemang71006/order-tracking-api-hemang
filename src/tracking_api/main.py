from fastapi import FastAPI

# M1: minimal FastAPI service for the Unified Order Tracking API.


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Using a factory function keeps application setup in one place and makes
    the app easy to create in tests later.
    """
    application = FastAPI(
        title="Unified Order Tracking API",
        version="0.1.0",
        description="Track orders from multiple courier partners in one place.",
    )

    # Health check endpoint: confirms the service is up and reports its version.
    @application.get("/health", status_code=200)
    def health_check() -> dict[str, str]:
        """Return the service status and current API version."""
        return {"status": "ok", "version": "0.1.0"}

    return application


# Module-level app instance so Uvicorn can start it with:
# uvicorn tracking_api.main:app --reload
app = create_app()
