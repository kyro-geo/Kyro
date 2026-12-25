"""Every paid call goes through `paid`: hold the highest cost and write it down, call, then record
the real cost (BR-30, NFR-15). Nothing is spent once a daily cap is reached. If the worker dies in
between, the call stays in the log as "running" with its highest cost, until the job
`settle_abandoned_calls` ends it.

A provider that failed several times in a row, in any worker, is paused for everyone (D-035): each
failure may be billed, so repeating it would spend the caps on nothing. Reaching a cap, nearing the
total cap and a paused provider each open an alert for the team."""

import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
import structlog
from psycopg.types.json import Jsonb

from kyro_api.logs import current_correlation_id
from kyro_api.measure.openai import ProviderError, Usage

log = structlog.stdlib.get_logger(__name__)
WARN_SHARE = Decimal("0.8")  # SEC-6
PAUSE_AFTER = 5  # Failures in a row, across workers.
PAUSE = timedelta(minutes=10)  # From the last failure; then one call may try again.
# Outcomes that say nothing about the provider: logged by one worker without calling it. They
# neither count towards a pause nor end one.
# The assistant gives up after a few seconds (D-120): its timeout says nothing about longer calls.
NOT_A_CALL = ("circuit_open", "provider_paused", "provider_rate_limit", "assistant_timeout")
# Failures that point to the provider, not to one question. Each may have been billed.
PROVIDER_FAILURES = (
    "provider_error",
    "provider_timeout",
    "provider_connection",
    "provider_bad_answer",
    "provider_unreachable",
    "provider_access_denied",
    "provider_quota",
)


class ProviderPausedError(ProviderError):
    def __init__(self) -> None:
        super().__init__("provider_paused")


def raise_alert(
    connection: psycopg.Connection[Any], kind: str, key: str, message: str, **detail: Any
) -> None:
    """For the team (CLAUDE.md Section 8). `detail` must hold no personal data. An alert that
    cannot be written is logged and never hides the result of the call around it."""
    try:
        connection.execute(
            "select private.raise_alert(%s, %s, %s, %s)", (kind, key, message, Jsonb(detail))
        )
    except psycopg.Error as error:
        log.error("alert_not_saved", kind=kind, key=key, error=type(error).__name__)
        return
    log.warning("alert", kind=kind, key=key)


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
        self._check_provider(provider)
        day, call_id = self._reserve(payer, purpose, provider, model, highest_cost)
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
            if not usage.known:
                usage = replace(usage, cost_usd=highest_cost)
            self._record(day, call_id, payer, usage, highest_cost, error_code, latency)
            if error_code is None:
                self._provider_works(provider)

    def _check_provider(self, provider: str) -> None:
        rows = self.connection.execute(
            "select status, error_code, created_at > now() - %s from llm_calls "
            "where provider = %s and status <> 'running' "
            "and coalesce(error_code, '') <> all(%s) order by created_at desc limit %s",
            (PAUSE, provider, list(NOT_A_CALL), PAUSE_AFTER),
        ).fetchall()
        failing = len(rows) == PAUSE_AFTER and all(
            status == "failed" and code in PROVIDER_FAILURES for status, code, _ in rows
        )
        if failing and rows[0][2]:
            raise_alert(
                self.connection, "provider_paused", provider,
                f"{provider} failed {PAUSE_AFTER} times in a row. Calls are paused for "
                f"{int(PAUSE.total_seconds() // 60)} minutes after each failure.",
                last_error=rows[0][1],
            )  # fmt: skip
            raise ProviderPausedError

    def _provider_works(self, provider: str) -> None:
        """A success ends the pause alert, so the next outage opens a new one and is emailed."""
        try:
            self.connection.execute(
                "update ops_alerts set resolved_at = now() where kind = 'provider_paused' "
                "and key = %s and resolved_at is null",
                (provider,),
            )
        except psycopg.Error as error:
            log.error("alert_not_resolved", error=type(error).__name__)

    def _reserve(
        self, payer: Payer, purpose: str, provider: str, model: str, amount: Decimal
    ) -> tuple[date, UUID]:
        day = self.today()
        call = None
        with self.connection.transaction():
            row = self.connection.execute(
                "select private.reserve_spend(%s, %s, %s, %s, %s)",
                (day, payer.user_id, amount, self.user_cap, self.total_cap),
            ).fetchone()
            scope = row[0] if row else "total"
            if scope is None:
                call = self.connection.execute(
                    "insert into llm_calls (user_id, brand_id, provider, model_id, purpose, "
                    "cost_usd, status, correlation_id, spend_day) "
                    "values (%s, %s, %s, %s, %s, %s, 'running', %s, %s) returning id",
                    (
                        payer.user_id,
                        payer.brand_id,
                        provider,
                        model,
                        purpose,
                        amount,
                        current_correlation_id(),
                        day,
                    ),
                ).fetchone()
        if scope is not None:
            log.warning("spend_cap_reached", scope=scope)
            # One alert a day for each cap. It names no account: the count says how often.
            raise_alert(
                self.connection, "spend_cap", f"{scope}:{day.isoformat()}",
                f"The daily {'total' if scope == 'total' else 'per-account'} spend cap was "
                f"reached on {day.isoformat()}. Paid calls are refused until the day ends.",
                day=day.isoformat(), scope=scope,
            )  # fmt: skip
            raise SpendCapReachedError(scope)
        assert call is not None  # noqa: S101 - the statement always returns the row
        return day, call[0]

    def _record(
        self,
        day: date,
        call_id: UUID,
        payer: Payer,
        usage: Usage,
        reserved: Decimal,
        error_code: str | None,
        latency_ms: int,
    ) -> None:
        with self.connection.transaction():
            # The call first, then the counters: the same order as settle_abandoned_calls, so the
            # two cannot wait for each other. If that job has already ended this call, its highest
            # cost is already spent and nothing more changes.
            updated = self.connection.execute(
                """
                update llm_calls set model_id = %s, tokens_in = %s, tokens_cached = %s,
                  tokens_out = %s, searches = %s, cost_usd = %s, status = %s, error_code = %s,
                  latency_ms = %s where id = %s and status = 'running' returning id
                """,
                (
                    usage.model_id,
                    usage.tokens_in,
                    usage.tokens_cached,
                    usage.tokens_out,
                    usage.searches,
                    usage.cost_usd,
                    "failed" if error_code else "succeeded",
                    error_code,
                    latency_ms,
                    call_id,
                ),
            ).fetchone()
            if updated is None:
                log.warning("call_already_settled", call_id=str(call_id))
                return
            self.connection.execute(
                "select private.settle_spend(%s, %s, %s, %s)",
                (day, payer.user_id, reserved, usage.cost_usd),
            )
            row = self.connection.execute(
                "select reserved_usd + spent_usd from spend_counters "
                "where day = %s and user_id is null",
                (day,),
            ).fetchone()
        if row and self.total_cap > 0 and row[0] >= WARN_SHARE * self.total_cap:
            share = float(row[0] / self.total_cap)
            log.warning("spend_near_cap", share=share)
            raise_alert(
                self.connection, "spend_near_cap", day.isoformat(),
                f"Spend on {day.isoformat()} reached {round(share * 100)}% of the daily total cap.",
                day=day.isoformat(), share=round(share, 3),
            )  # fmt: skip


def settle_abandoned_calls(connection: psycopg.Connection[Any]) -> int:
    """For the job: ends calls whose worker died, keeping their highest cost as spent."""
    row = connection.execute("select private.settle_abandoned_calls()").fetchone()
    ended = int(row[0]) if row else 0
    if ended:
        raise_alert(
            connection, "abandoned_calls", datetime.now(UTC).date().isoformat(),
            "Paid calls were left running by a worker that stopped. Their highest cost counts.",
            calls=ended,
        )  # fmt: skip
    return ended
