"""Entry point: `uvicorn kyro_api.main:app`."""

from fastapi import FastAPI

from kyro_api import health
from kyro_api.logs import configure_logging
from kyro_api.middleware import CorrelationMiddleware
from kyro_api.settings import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    local = settings.environment == "local"
    app = FastAPI(
        title="Kyro API",
        version="0.0.0",
        # The interactive documentation is a development tool.
        docs_url="/docs" if local else None,
        redoc_url=None,
        openapi_url="/openapi.json" if local else None,
    )
    app.add_middleware(CorrelationMiddleware)
    app.include_router(health.router)
    return app


app = create_app()
