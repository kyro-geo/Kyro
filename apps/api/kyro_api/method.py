"""Public: the scoring method's design defaults, for Documentation (FR-9.5, NFR-13).

The pages read the weights and limits from here, so the text can never drift from the code. They
are design defaults (CLAUDE.md Section 3.5), and the page says so.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.measure.stats import (
    CVI_WEIGHTS,
    FORECAST_AFTER_WEEKS,
    RERUN_HIGH,
    RERUN_LOW,
    STATS_VERSION,
)

router = APIRouter(prefix="/api", tags=["method"])


class CviWeights(BaseModel):
    measured: float
    readiness: float
    google: float


class Method(BaseModel):
    version: str
    confidence: float
    cvi_weights: CviWeights
    rerun_low: float
    rerun_high: float
    forecast_after_weeks: int
    validated: bool  # False: the weights are design defaults, not fitted to outcomes.


@router.get("/method", operation_id="getMethod")
def get_method() -> Method:
    measured, readiness, google = CVI_WEIGHTS
    return Method(
        version=STATS_VERSION,
        confidence=0.95,
        cvi_weights=CviWeights(measured=measured, readiness=readiness, google=google),
        rerun_low=RERUN_LOW,
        rerun_high=RERUN_HIGH,
        forecast_after_weeks=FORECAST_AFTER_WEEKS,
        validated=False,
    )
