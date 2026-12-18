"""Rules that keep a measurement honest, whatever the code above does."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
import pytest
from psycopg import errors
from seed import Account, insert

Connection = psycopg.Connection[Any]
NOW = datetime.now(UTC)
WEEK = NOW.date() - timedelta(days=NOW.weekday())


@pytest.fixture
def probe(connection: Connection, account: Account) -> dict[str, Any]:
    row = connection.execute(
        "select id from prompts where brand_id = %s", (account.brand_id,)
    ).fetchone()
    assert row is not None
    prompt: UUID = row[0]
    return {"brand_id": account.brand_id, "prompt_id": prompt, "engine": "chatgpt", "week": WEEK}


def test_nothing_in_a_shared_answer_identifies_a_customer(connection: Connection) -> None:
    """NFR-10: no such column, and no link to a customer's table."""
    columns = {
        name
        for (name,) in connection.execute(
            "select column_name from information_schema.columns where table_schema = 'public' "
            "and table_name = 'shared_answers'"
        )
    }
    assert columns == {
        *("id", "normalized_text", "engine", "model_id", "country", "city", "language", "week"),
        *("run_no", "answer_text", "raw", "answered_at"),
    }
    assert connection.execute(
        "select array_agg(confrelid::regclass::text) from pg_constraint "
        "where conrelid = 'shared_answers'::regclass and contype = 'f'"
    ).fetchone() == (["engines"],)


def test_one_shared_answer_per_market(connection: Connection, account: Account) -> None:
    """D-008: an answer for Lahore does not serve London."""
    copy = (
        "insert into shared_answers (normalized_text, engine, model_id, city, language, week, "
        "run_no, answer_text, raw, answered_at) select normalized_text, engine, model_id, %s, "
        "language, week, run_no, answer_text, raw, answered_at from shared_answers limit 1"
    )
    connection.execute(copy, ("Lahore",))
    connection.execute(copy, ("London",))
    with pytest.raises(errors.UniqueViolation):
        connection.execute(copy, ("London",))


def test_a_retried_job_cannot_ask_twice(connection: Connection, probe: dict[str, Any]) -> None:
    insert(connection, "probe_runs", **probe, run_no=2)
    for run_no in (1, 2):
        with pytest.raises(errors.UniqueViolation), connection.transaction():
            insert(connection, "probe_runs", **probe, run_no=run_no)


@pytest.mark.parametrize(
    "wrong",
    [
        {"status": "succeeded"},
        {"status": "succeeded", "answered_at": NOW, "answer_text": "No exact model"},
        {"status": "succeeded", "answered_at": NOW, "answer_text": " ", "model_id": "example-1"},
        {"status": "failed", "answered_at": NOW, "answer_text": "Text", "model_id": "example-1"},
        {"status": "failed", "answer_text": "Text"},
        {"week": WEEK + timedelta(days=1)},
    ],
)
def test_a_run_is_an_answer_or_a_failure(
    connection: Connection, probe: dict[str, Any], wrong: dict[str, Any]
) -> None:
    with pytest.raises(errors.CheckViolation):
        insert(connection, "probe_runs", **{**probe, "run_no": 3, **wrong})


def test_a_shared_answer_must_answer_the_same_question(
    connection: Connection, account: Account, probe: dict[str, Any]
) -> None:
    row = connection.execute(
        "select shared_answer_id from probe_runs where shared_answer_id is not null"
    ).fetchone()
    assert row is not None
    answer = {
        "status": "succeeded",
        "model_id": "example-1",
        "answered_at": NOW,
        "shared_answer_id": row[0],
    }
    with pytest.raises(errors.CheckViolation), connection.transaction():
        insert(connection, "probe_runs", **probe, **answer, run_no=2)
    next_week = {**probe, "week": WEEK + timedelta(days=7)}
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "probe_runs", **next_week, **answer)
    connection.execute("delete from probe_runs where spot_check_id is null")
    for wrong, error in (
        ({"engine": "claude"}, errors.ForeignKeyViolation),
        ({"week": WEEK + timedelta(days=14)}, errors.CheckViolation),
    ):
        with pytest.raises(error), connection.transaction():
            insert(connection, "probe_runs", **{**probe, **wrong}, **answer)
    with pytest.raises(errors.CheckViolation), connection.transaction():
        connection.execute("update engines set may_cache = false")
        insert(connection, "probe_runs", **probe, **answer)
    with connection.transaction(force_rollback=True):
        insert(connection, "probe_runs", **probe, **answer)
    for text, is_branded in (("another question", False), ("best shop for account a", True)):
        connection.execute("update prompts set status = 'removed'")
        prompt = insert(
            connection,
            "prompts",
            brand_id=account.brand_id,
            text=text,
            normalized_text=text,
            is_branded=is_branded,
            source="user",
        )
        with pytest.raises(errors.CheckViolation), connection.transaction():
            insert(connection, "probe_runs", **{**probe, "prompt_id": prompt}, **answer)


def test_answers_are_shared_only_where_the_terms_allow(
    connection: Connection, account: Account
) -> None:
    """D-008."""
    with pytest.raises(errors.CheckViolation):
        connection.execute(
            "insert into shared_answers (normalized_text, engine, model_id, language, week, "
            "run_no, answer_text, raw, answered_at) select normalized_text, 'gemini', model_id, "
            "language, week, run_no, answer_text, raw, answered_at from shared_answers limit 1"
        )


def test_an_asked_question_keeps_its_text(connection: Connection, account: Account) -> None:
    connection.execute("update prompts set status = 'paused', pause_reason = 'user'")
    connection.execute("update prompts set is_branded = true")
    for change in ("text = 'x'", "normalized_text = 'x'", "is_branded = false"):
        with pytest.raises(errors.RestrictViolation), connection.transaction():
            connection.execute(f"update prompts set {change}")  # noqa: S608


def test_a_retried_spot_check_is_stored_once(connection: Connection, account: Account) -> None:
    with pytest.raises(errors.UniqueViolation):
        connection.execute(
            "insert into spot_checks (brand_id, prompt_ids, engines, idempotency_key) "
            "select brand_id, prompt_ids, engines, idempotency_key from spot_checks"
        )


def test_a_spot_check_never_uses_a_shared_answer(connection: Connection, account: Account) -> None:
    with pytest.raises(errors.CheckViolation):
        connection.execute(
            "update probe_runs set answer_text = null, "
            "shared_answer_id = (select id from shared_answers limit 1) "
            "where spot_check_id is not null"
        )


@pytest.mark.parametrize(
    "wrong",
    [
        {"measured": 50, "ci_low": 40, "ci_high": 60},
        {"measured": 50, "runs": 10},
        {"runs": 1, "mentions": 2},
        {"cvi": 101},
    ],
)
def test_a_score_needs_answers_and_a_band(
    connection: Connection, account: Account, wrong: dict[str, Any]
) -> None:
    score = {"brand_id": account.brand_id, "week": WEEK, "config_version": "1"}
    insert(connection, "scores", **score, engine="claude")  # Not measured yet.
    with pytest.raises(errors.CheckViolation):
        insert(connection, "scores", **score, engine="gemini", **wrong)


def test_one_snapshot_a_week(connection: Connection, account: Account) -> None:
    score = {"brand_id": account.brand_id, "week": WEEK, "config_version": "1"}
    insert(connection, "scores", **score)
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "scores", **score)
    share = {
        "brand_id": account.brand_id, "week": WEEK, "k": 1, "n": 2, "questions": 2,
        "engines": [], "answered_through": "2026-12-01", "config_version": "1",
    }  # fmt: skip
    insert(connection, "sov_snapshots", **share)
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "sov_snapshots", **share)


def test_a_verdict_on_facts_quotes_its_evidence(connection: Connection, account: Account) -> None:
    with pytest.raises(errors.CheckViolation):
        connection.execute("update claims set evidence_quote = null")


def test_only_engines_with_checked_terms_are_on(connection: Connection) -> None:
    """D-030, D-039, D-041, D-042: no other engine is called. Answers are shared between
    customers only for an engine whose terms allow it: Anthropic's do (D-043); OpenAI's, Google's
    and Perplexity's do not, or not clearly."""
    assert connection.execute(
        "select id from engines where enabled union all "
        "select e from plans, unnest(engines) e where e not in (select id from engines) "
        "order by 1"
    ).fetchall() == [("chatgpt",), ("claude",), ("gemini",), ("perplexity",)]
    assert connection.execute("select id from engines where may_cache").fetchall() == [("claude",)]
