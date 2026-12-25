"""Entry point: `uvicorn kyro_api.main:app`."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from kyro_api import (
    account,
    account_data,
    admin,
    agency,
    assistant,
    brands,
    competitors,
    email_events,
    health,
    method,
    new_pages,
    notifications,
    outcomes,
    profile,
    report,
    results,
    share_of_voice,
    spot_checks,
    support,
    topic_gaps,
    visibility,
)
from kyro_api.billing import routes as billing
from kyro_api.billing import webhooks as billing_webhooks
from kyro_api.blog import drafts as blog_drafts
from kyro_api.blog import generation as blog_generation
from kyro_api.blog import live as blog_live
from kyro_api.blog import metadata as blog_metadata
from kyro_api.blog import output as blog_output
from kyro_api.blog import topics as blog_topics
from kyro_api.google import routes as google
from kyro_api.google import summary as google_summary
from kyro_api.improve import (
    evidence,
    export,
    generation,
    github_routes,
    jsonld,
    live,
    structure,
)
from kyro_api.improve import routes as improve
from kyro_api.keywords import routes as keyword_routes
from kyro_api.logs import configure_logging
from kyro_api.middleware import CorrelationMiddleware
from kyro_api.offsite import drafts as offsite_drafts
from kyro_api.offsite import progress as offsite_progress
from kyro_api.offsite import reddit as offsite_reddit
from kyro_api.offsite import reviews as offsite_reviews
from kyro_api.offsite import routes as offsite
from kyro_api.page_builder import batches as page_batches
from kyro_api.page_builder import generation as page_generation
from kyro_api.page_builder import live as page_live
from kyro_api.page_builder import output as page_output
from kyro_api.page_builder import routes as page_builder
from kyro_api.settings import get_settings


def refuse_input(_: Request, error: Exception) -> JSONResponse:
    """Which field is wrong and why, without repeating what was sent."""
    assert isinstance(error, RequestValidationError)  # noqa: S101 - registered for this type
    detail = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in error.errors()
    ]
    return JSONResponse({"detail": detail}, 422)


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
    app.add_exception_handler(RequestValidationError, refuse_input)
    app.add_middleware(CorrelationMiddleware)
    app.include_router(health.router)
    app.include_router(account.router)
    app.include_router(method.router)
    app.include_router(notifications.router)
    app.include_router(profile.router)
    app.include_router(brands.router)
    app.include_router(agency.router)
    app.include_router(results.router)
    app.include_router(visibility.router)
    app.include_router(spot_checks.router)
    app.include_router(competitors.router)
    app.include_router(share_of_voice.router)
    app.include_router(topic_gaps.router)
    app.include_router(keyword_routes.router)
    app.include_router(new_pages.router)
    app.include_router(report.router)
    app.include_router(google.router)
    app.include_router(google_summary.router)
    app.include_router(improve.router)
    app.include_router(generation.router)
    app.include_router(jsonld.router)
    app.include_router(export.router)
    app.include_router(github_routes.router)
    app.include_router(live.router)
    app.include_router(structure.router)
    app.include_router(evidence.router)
    app.include_router(blog_topics.router)
    app.include_router(blog_generation.router)
    app.include_router(blog_drafts.router)
    app.include_router(blog_metadata.router)
    app.include_router(blog_output.router)
    app.include_router(blog_live.router)
    app.include_router(offsite.router)
    app.include_router(offsite_drafts.router)
    app.include_router(offsite_reddit.router)
    app.include_router(offsite_reviews.router)
    app.include_router(offsite_progress.router)
    app.include_router(page_builder.router)
    app.include_router(page_batches.router)
    app.include_router(page_generation.router)
    app.include_router(page_output.router)
    app.include_router(page_live.router)
    app.include_router(outcomes.router)
    app.include_router(admin.router)
    app.include_router(billing.router)
    app.include_router(account_data.router)
    app.include_router(billing_webhooks.router)
    app.include_router(email_events.router)
    app.include_router(support.router)
    app.include_router(assistant.router)
    return app


app = create_app()
