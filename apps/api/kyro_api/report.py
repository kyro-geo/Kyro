"""The PDF audit report: what the print page may show (FR-8.3, FT-44, D-097).

The report is the dashboard drawn on a print page; the browser saves it as a PDF. This endpoint
only decides, on the server, whether the plan includes the report and its white-label option.
"""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import responses

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["reports"])

FEATURE = "pdf_report"
WHITE_LABEL = "white_label"


class Report(BaseModel):
    white_label: bool  # True: no Kyro name or link on the report (Agency).
    white_label_available: bool  # Whether to offer the option at all.
    generated_at: datetime


@router.get("/report", operation_id="getReport", responses=responses(401, 402, 403, 404))
def get_report(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    white_label: Annotated[bool, Query()] = False,
) -> Report:
    """402 without the report on the plan, and 402 for a white-label request off Agency: the
    page then shows the standard report (FR-8.3)."""
    rights = limits(connection, user)
    rights.require(FEATURE)
    allowed = rights.allows(WHITE_LABEL)
    if white_label:
        rights.require(WHITE_LABEL)
    return Report(
        white_label=white_label and allowed,
        white_label_available=allowed,
        generated_at=datetime.now(UTC),
    )
