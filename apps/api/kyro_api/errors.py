"""One shape for every refusal that the web app explains to the customer."""

from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel


class Problem(BaseModel):
    code: str
    message: str
    required_plan: str | None = None  # With 402: the cheapest plan that allows it.
    required_add_on: str | None = None  # With 402 when no plan is larger: the add-on to buy.


class ProblemResponse(BaseModel):
    detail: Problem


def problem(
    status: int,
    code: str,
    message: str,
    required_plan: str | None = None,
    required_add_on: str | None = None,
) -> HTTPException:
    detail = Problem(
        code=code, message=message, required_plan=required_plan, required_add_on=required_add_on
    )
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return HTTPException(status, detail.model_dump(), headers)


def responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """For the API description, so the generated types know the refusals."""
    return {status: {"model": ProblemResponse} for status in statuses}
