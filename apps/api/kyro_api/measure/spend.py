"""Every paid call goes through `paid`: hold the highest cost, call, then record the real cost
(BR-30, NFR-15). Nothing is spent once a daily cap is reached."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
import structlog

from kyro_api.logs import current_correlation_id
from kyro_api.measure.openai import ProviderError, Usage

log = structlog.stdlib.get_logger(__name__)
WARN_SHARE = Decimal("0.8")  # SEC-6


class SpendCapReachedError(Exception):
    """`scope` is "total" for the whole service or "user" for one account."""

    def __init__(self, scope: str) -> None:
        super().__init__(scope)
        self.scope = scope


@dataclass(frozen=True)
class Payer:
    user_id: UUID
    brand_id: UUID


@dataclass(frozen=True)
class SpendGuard:
    """`connection` must be in autocommit mode: a held amount counts at once for everyone."""

    connection: psycopg.Connection[Any]
    total_cap: Decimal
    user_cap: Decimal
    today: Callable[[], date] = lambda: datetime.now(UTC).date()

    def paid[T](
        self,
        call: Callable[[], T],
        *,
        usage_of: Callable[[T], Usage],
        payer: Payer,
        purpose: str,
        provider: str,
        model: str,
        highest_cost: Decimal,
    ) -> T:
        if not self.connection.autocommit:
            raise RuntimeError("the spend guard needs an autocommit connection")
        day = self._reserve(payer, highest_cost)
        started = time.monotonic()
        error_code: str | None = None
        # If anything unforeseen happens, assume the highest cost rather than none.
        usage = Usage(model, cost_usd=highest_cost)
        try:
            result = call()
            usage = usage_of(result)
            return result
        except ProviderError as error:
            error_code = error.code
            if error.usage:
                usage = error.usage
            elif not error.maybe_billed:
                usage = Usage(model)
            raise
        except BaseException:
            error_code = "unexpected_error"
            raise
        finally:
            latency = round((time.monotonic() - started) * 1000)
            self._record(day, payer, purpose, provider, usage, highest_cost, error_code, latency)

    def _reserve(self, payer: Payer, amount: Decimal) -> date:
        day = self.today()
        row = self.connection.execute(
            "select private.reserve_spend(%s, %s, %s, %s, %s)",
            (day, payer.user_id, amount, self.user_cap, self.total_cap),
        ).fetchone()
        scope = row[0] if row else "total"
        if scope is not None:
            log.warning("spend_cap_reached", scope=scope)
            raise SpendCapReachedError(scope)
        return day

    def _record(
        self,
        day: date,
        payer: Payer,
        purpose: str,
        provider: str,
        usage: Usage,
        reserved: Decimal,
        error_code: str | None,
        latency_ms: int,
    ) -> None:
        with self.connection.transaction():
            self.connection.execute(
                "select private.settle_spend(%s, %s, %s, %s)",
                (day, payer.user_id, reserved, usage.cost_usd),
            )
            self.connection.execute(
                """
                insert into llm_calls (user_id, brand_id, provider, model_id, purpose, tokens_in,
                  tokens_cached, tokens_out, searches, cost_usd, status, error_code, latency_ms,
                  correlation_id)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    payer.user_id,
                    payer.brand_id,
                    provider,
                    usage.model_id,
                    purpose,
                    usage.tokens_in,
                    usage.tokens_cached,
                    usage.tokens_out,
                    usage.searches,
                    usage.cost_usd,
                    "failed" if error_code else "succeeded",
                    error_code,
                    latency_ms,
                    current_correlation_id(),
                ),
            )
            row = self.connection.execute(
                "select reserved_usd + spent_usd from spend_counters "
                "where day = %s and user_id is null",
                (day,),
            ).fetchone()
        if row and row[0] >= WARN_SHARE * self.total_cap:
            log.warning("spend_near_cap", share=float(row[0] / self.total_cap))
