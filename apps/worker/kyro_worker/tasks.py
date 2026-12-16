"""Background jobs. Crawl, probe, score and the others arrive with their phases."""

import structlog
from kyro_api.logs import current_correlation_id

from kyro_worker.app import app

log = structlog.stdlib.get_logger(__name__)


@app.task(name="kyro.ping")  # type: ignore[untyped-decorator]
def ping() -> str | None:
    """Prove that the queue and a worker are connected. Returns the correlation ID it ran under."""
    log.info("ping")
    return current_correlation_id()
