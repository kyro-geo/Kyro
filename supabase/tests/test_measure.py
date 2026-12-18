"""Spend caps, and asking, reading and scoring in a real database. No provider is called."""

import threading
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
import pytest
from kyro_api.measure.engines import Answer, Citation, Market
from kyro_api.measure.openai import ProviderError, Usage
from kyro_api.measure.parse import Reading
from kyro_api.measure.run import measure, queue_week, score_week, week_of
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from psycopg import errors
from seed import create_user, insert

Connection = psycopg.Connection[Any]
DAY = date(2026, 12, 17)
WEEK = date(2026, 12, 14)
COST = Decimal("0.01")


@pytest.fixture
def committed(database_url: str) -> Iterator[Connection]:
    """Autocommit, as in the worker. Rows are removed afterwards."""
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute("delete from spend_counters")
        yield connection
        connection.execute("delete from llm_calls")
        connection.execute("delete from spend_counters")
        connection.execute("delete from auth.users where email like '%@example.test'")


@pytest.fixture
def payer(committed: Connection) -> Payer:
    user = create_user(committed)
    brand = insert(
        committed, "brands", user_id=user, domain="shop.example", name="Shop", city="Lahore",
        country="PK",
    )  # fmt: skip
    return Payer(user, brand)


def guard(connection: Connection, total: str = "1", user: str = "1") -> SpendGuard:
    return SpendGuard(connection, Decimal(total), Decimal(user), today=lambda: DAY)


def pay(
    spender: SpendGuard, payer: Payer, call: Callable[[], Usage], highest: str = "0.1"
) -> Usage:
    return spender.paid(
        call, usage_of=lambda usage: usage, payer=payer, purpose="probe", provider="openai",
        model="m", highest_cost=Decimal(highest),
    )  # fmt: skip


def test_a_call_is_in_the_log_before_it_is_made(committed: Connection, payer: Payer) -> None:
    """If the worker dies, the log still shows the call with its highest cost."""

    def call() -> Usage:
        row = committed.execute("select status, cost_usd from llm_calls").fetchone()
        assert row == ("running", Decimal("0.1"))
        return Usage("m")

    pay(guard(committed), payer, call)


def counters(connection: Connection) -> list[tuple[bool, Decimal, Decimal]]:
    return connection.execute(
        "select user_id is null, reserved_usd, spent_usd from spend_counters order by 1"
    ).fetchall()


def fail(error: BaseException) -> Callable[[], Any]:
    def call() -> Any:
        raise error

    return call


def test_a_call_is_recorded_with_its_real_cost(committed: Connection, payer: Payer) -> None:
    pay(guard(committed), payer, lambda: Usage("m-1", 10, 5, 7, 2, COST))
    assert counters(committed) == [(False, 0, COST), (True, 0, COST)]
    row = committed.execute(
        "select user_id, brand_id, model_id, tokens_in, tokens_cached, tokens_out, searches, "
        "cost_usd, status from llm_calls"
    ).fetchall()
    assert row == [(payer.user_id, payer.brand_id, "m-1", 10, 5, 7, 2, COST, "succeeded")]


@pytest.mark.parametrize(
    ("error", "spent"),
    [
        (ProviderError("refused"), "0"),
        (ProviderError("cut", usage=Usage("m", cost_usd=COST)), "0.01"),
        (ProviderError("odd", usage=Usage("m", known=False)), "0.1"),
        (ProviderError("timeout", maybe_billed=True), "0.1"),  # Unknown: assume the highest.
        (RuntimeError("bug"), "0.1"),
        (KeyboardInterrupt(), "0.1"),
    ],
)
def test_failed_calls_release_or_spend_what_they_held(
    committed: Connection, payer: Payer, error: BaseException, spent: str
) -> None:
    with pytest.raises(type(error)):
        pay(guard(committed), payer, fail(error))
    assert counters(committed) == [(False, 0, Decimal(spent)), (True, 0, Decimal(spent))]
    assert committed.execute("select status, cost_usd from llm_calls").fetchall() == [
        ("failed", Decimal(spent))
    ]


@pytest.mark.parametrize(
    ("total", "user", "scope"), [("0.15", "1", "total"), ("1", "0.15", "user"), ("0", "1", "total")]
)
def test_nothing_is_called_over_a_cap(
    committed: Connection, payer: Payer, total: str, user: str, scope: str
) -> None:
    spender = guard(committed, total, user)
    calls: list[int] = []

    def call() -> Usage:
        calls.append(1)
        return Usage("m", cost_usd=Decimal("0.1"))

    with pytest.raises(SpendCapReachedError) as caught:
        for _ in range(5):
            pay(spender, payer, call)
    assert caught.value.scope == scope
    assert len(calls) == (0 if total == "0" else 1)


def test_calls_at_the_same_time_stay_below_the_cap(
    database_url: str, committed: Connection, payer: Payer
) -> None:
    start = threading.Barrier(8)
    results: list[str] = []

    def work() -> None:
        with psycopg.connect(database_url, autocommit=True) as connection:
            start.wait()
            for _ in range(5):
                try:
                    pay(guard(connection, "0.55"), payer, lambda: Usage("m", cost_usd=COST * 10))
                    results.append("paid")
                except SpendCapReachedError:
                    results.append("refused")

    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count("paid") == 5
    assert counters(committed) == [(False, 0, Decimal("0.5")), (True, 0, Decimal("0.5"))]


def test_the_guard_refuses_unsafe_use(
    database_url: str, committed: Connection, payer: Payer
) -> None:
    with (
        psycopg.connect(database_url) as connection,
        pytest.raises(RuntimeError, match="autocommit"),
    ):
        pay(guard(connection), payer, lambda: Usage("m"))
    for amount in ("0", "-1"):
        with pytest.raises(errors.InvalidParameterValue):
            pay(guard(committed), payer, lambda: Usage("m"), highest=amount)


class FakeEngine:
    id = "chatgpt"
    provider = "openai"
    model = "m"
    highest_cost = Decimal("0.1")

    def __init__(self, *results: Answer | ProviderError) -> None:
        self.results = list(results)
        self.asked: list[tuple[str, Market]] = []

    def ask(self, question: str, market: Market) -> Answer:
        self.asked.append((question, market))
        result = self.results.pop(0)
        if isinstance(result, ProviderError):
            raise result
        return result


class FakeReader:
    provider = "openai"
    model = "m"
    highest_cost = Decimal("0.01")

    def __init__(self, *results: Reading | ProviderError) -> None:
        self.results = list(results)

    def read(self, question: str, text: str, brand: Any) -> tuple[Reading, Usage]:
        result = self.results.pop(0)
        if isinstance(result, ProviderError):
            raise result
        return result, Usage("m", cost_usd=COST)


def reply(text: str, *domains: str) -> Answer:
    sources = [Citation(f"https://{domain}/", "", domain) for domain in domains]
    return Answer(text, text, sources, {"t": "a"}, Usage("m-1", searches=1, cost_usd=COST))


def said(*names: str, tone: Any = "absent", quote: str = "") -> Reading:
    return Reading(businesses=list(names), sentiment=tone, quote=quote)


def questions(connection: Connection, payer: Payer, count: int) -> None:
    for number in range(count):
        insert(
            connection, "prompts", brand_id=payer.brand_id, text=f"q{number}",
            normalized_text=f"q{number}", is_branded=False, source="suggested", status="active",
            activated_at=datetime.now(UTC),
        )  # fmt: skip


def run_all(
    connection: Connection, payer: Payer, engine: FakeEngine, reader: FakeReader, **caps: str
) -> list[UUID]:
    runs = queue_week(connection, payer.brand_id, "chatgpt", WEEK)
    waits: list[float] = []
    for run in runs:
        measure(connection, run, engine, reader, guard(connection, **caps), waits.append)  # type: ignore[arg-type]
    return runs


def score(connection: Connection, payer: Payer) -> Any:
    score_week(connection, payer.brand_id, "chatgpt", WEEK)
    return connection.execute(
        "select measured, ci_low, ci_high, runs, mentions, model_id from scores"
    ).fetchone()


def test_a_week_from_questions_to_score(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 2)
    engine = FakeEngine(
        reply("Try Shop, it is great. Rival too.", "shop.example", "list.example"),
        reply("Rival is the best."),
    )
    reader = FakeReader(said("Rival", "Shop", tone="promoted", quote="it is great"), said("Rival"))
    runs = run_all(committed, payer, engine, reader)
    assert engine.asked[0] == ("q0", Market("PK", "Lahore"))
    # One of two: 100 * (0.35 + 0.25 + 0.20 + 0.20) / 2
    measured, low, high, count, mentions, model = score(committed, payer)
    assert (measured, count, mentions, model) == (50, 2, 1, "m-1")
    assert low < measured < high
    rows = committed.execute(
        "select name, is_own, rank, sentiment from mentions where run_id = %s order by rank",
        (runs[0],),
    ).fetchall()
    assert rows == [("Shop", True, 1, "promoted"), ("Rival", False, 2, None)]
    own = committed.execute("select domain from citations where is_own").fetchall()
    assert own == [("shop.example",)]

    # Everything again: no second question, no second cost, the same score.
    assert queue_week(committed, payer.brand_id, "chatgpt", WEEK) == []
    for run in runs:
        measure(committed, run, engine, reader, guard(committed))  # type: ignore[arg-type]
    assert score(committed, payer)[0] == 50
    assert committed.execute("select count(*) from llm_calls").fetchone() == (4,)


def test_failed_questions_are_left_out_and_can_be_asked_again(
    committed: Connection, payer: Payer
) -> None:
    questions(committed, payer, 2)
    down = ProviderError("provider_error", retry=True, wait=0)
    engine = FakeEngine(down, down, down, reply("Shop is fine."))
    run_all(committed, payer, engine, FakeReader(said(tone="neutral", quote="Shop is fine")))
    assert len(engine.asked) == 4  # NFR-6: three attempts for the first question.
    assert score(committed, payer)[3:5] == (1, 1)  # Never counted as "not named".
    failed = committed.execute("select error_code from probe_runs where status = 'failed'")
    assert failed.fetchall() == [("provider_error",)]

    run_all(committed, payer, FakeEngine(reply("Nobody.")), FakeReader(said()))
    assert score(committed, payer)[3:5] == (2, 1)


def test_an_answer_that_was_not_read_gives_no_score(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    bad = ProviderError("reading_invalid", retry=True, wait=0)
    run_all(committed, payer, FakeEngine(reply("Shop.")), FakeReader(bad, bad, bad))
    assert score(committed, payer)[:4] == (None, None, None, 1)
    # Only the reading is repeated: the answer is already paid for.
    engine = FakeEngine()
    run_all(committed, payer, engine, FakeReader(said(tone="neutral", quote="Shop")))
    assert engine.asked == []
    assert score(committed, payer)[0] == 67  # 35 + 20 + 12


def test_a_job_that_runs_again_does_not_pay_again(committed: Connection, payer: Payer) -> None:
    """Found by the independent review: copies of a job asked a failed question each time."""
    questions(committed, payer, 1)
    refused = ProviderError("provider_refused_request")
    engine = FakeEngine(refused)
    (run,) = run_all(committed, payer, engine, FakeReader())
    measure(committed, run, engine, FakeReader(), guard(committed))  # type: ignore[arg-type]
    assert len(engine.asked) == 1

    (again,) = queue_week(committed, payer.brand_id, "chatgpt", WEEK)
    assert again == run
    assert queue_week(committed, payer.brand_id, "chatgpt", WEEK) == []  # It is on its way.
    committed.execute("update probe_runs set queued_at = now() - interval '1 hour'")
    assert queue_week(committed, payer.brand_id, "chatgpt", WEEK) == [run]  # It was lost.


def test_an_unexpected_error_does_not_leave_a_question_running(
    committed: Connection, payer: Payer
) -> None:
    questions(committed, payer, 1)
    unstorable = reply("a")
    object.__setattr__(unstorable, "text", "a\x00b")
    with pytest.raises(Exception, match=r"NUL|0x00"):
        run_all(committed, payer, FakeEngine(unstorable), FakeReader())
    row = committed.execute("select status, error_code from probe_runs").fetchone()
    assert row == ("failed", "internal_error")


def test_a_disabled_engine_is_not_asked(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    engine = FakeEngine()
    committed.execute("update engines set enabled = false where id = 'chatgpt'")
    try:
        run_all(committed, payer, engine, FakeReader())
    finally:
        committed.execute("update engines set enabled = true where id = 'chatgpt'")
    assert engine.asked == []
    assert committed.execute("select error_code from probe_runs").fetchone() == ("engine_disabled",)


def test_a_tone_that_stays_unknown_gives_no_score(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    reader = FakeReader(said(tone="promoted", quote="not in the answer"))
    run_all(committed, payer, FakeEngine(reply("Shop.")), reader)
    assert score(committed, payer)[0] is None


def test_the_daily_cap_stops_the_questions(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 3)
    engine = FakeEngine(reply("a"), reply("b"), reply("c"))
    run_all(committed, payer, engine, FakeReader(said(), said(), said()), total="0.105")
    assert len(engine.asked) == 1
    rows = committed.execute(
        "select status, error_code, count(*) from probe_runs group by 1, 2 order by 3"
    ).fetchall()
    assert rows == [("succeeded", None, 1), ("failed", "spend_cap_total", 2)]


def test_no_score_while_a_question_waits(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    queue_week(committed, payer.brand_id, "chatgpt", WEEK)
    assert score(committed, payer)[:4] == (None, None, None, 0)


def test_two_workers_ask_once(database_url: str, committed: Connection, payer: Payer) -> None:
    """A job can be delivered twice."""
    questions(committed, payer, 1)
    (run,) = queue_week(committed, payer.brand_id, "chatgpt", WEEK)
    engine = FakeEngine(reply("Nobody."))

    class SecondWorkerDuringTheCall(FakeEngine):
        def ask(self, question: str, market: Market) -> Answer:
            with psycopg.connect(database_url, autocommit=True) as other:
                measure(other, run, FakeEngine(), FakeReader(), guard(other))  # type: ignore[arg-type]
            return engine.ask(question, market)

    measure(
        committed, run, SecondWorkerDuringTheCall(), FakeReader(said()), guard(committed)  # type: ignore[arg-type]
    )  # fmt: skip
    assert len(engine.asked) == 1


def test_a_rerun_is_kept_but_not_scored(committed: Connection, payer: Payer) -> None:
    """D-044: a re-run depends on the first answer, so scoring it would bias the score."""
    questions(committed, payer, 1)
    run_all(committed, payer, FakeEngine(reply("Nobody.")), FakeReader(said()))
    before = score(committed, payer)
    assert (before[0], before[3], before[4]) == (0, 1, 0)
    (prompt,) = committed.execute("select id from prompts").fetchone()
    (rerun,) = committed.execute(
        "insert into probe_runs (brand_id, prompt_id, engine, week, run_no) "
        "values (%s, %s, 'chatgpt', %s, 2) returning id",
        (payer.brand_id, prompt, WEEK),
    ).fetchone()
    measure(
        committed, rerun, FakeEngine(reply("Shop is fine.")),  # type: ignore[arg-type]
        FakeReader(said("Shop", tone="neutral", quote="Shop is fine")), guard(committed),
    )  # fmt: skip
    assert committed.execute("select count(*) from mentions where is_own").fetchone() == (1,)
    assert score(committed, payer) == before


def test_a_week_starts_on_monday_where_the_user_lives() -> None:
    sunday_evening_utc = datetime(2026, 12, 20, 20, tzinfo=UTC)  # Already Monday in Karachi.
    assert week_of(sunday_evening_utc, "Asia/Karachi") == date(2026, 12, 21)
    assert week_of(sunday_evening_utc, "UTC") == date(2026, 12, 14)


def test_an_engine_without_a_key_fails_visibly(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    (run,) = queue_week(committed, payer.brand_id, "chatgpt", WEEK)
    measure(committed, run, None, FakeReader(), guard(committed))
    row = committed.execute("select status, error_code from probe_runs").fetchone()
    assert row == ("failed", "engine_not_configured")
    assert committed.execute("select count(*) from llm_calls").fetchone() == (0,)


def test_an_answer_waits_when_no_reader_has_a_key(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    (run,) = queue_week(committed, payer.brand_id, "chatgpt", WEEK)
    measure(committed, run, FakeEngine(reply("Shop.")), None, guard(committed))  # type: ignore[arg-type]
    row = committed.execute("select status, error_code, parsed_at from probe_runs").fetchone()
    assert row == ("succeeded", "parser_not_configured", None)
    assert score(committed, payer)[0] is None
    # Once a reader exists, only the reading is done: the answer is already paid for.
    (again,) = queue_week(committed, payer.brand_id, "chatgpt", WEEK)
    engine = FakeEngine()
    measure(
        committed, again, engine, FakeReader(said(tone="neutral", quote="Shop")), guard(committed)
    )  # type: ignore[arg-type]
    assert engine.asked == []
    assert score(committed, payer)[0] == 67


def test_google_suggestions_are_kept_with_the_answer(committed: Connection, payer: Payer) -> None:
    questions(committed, payer, 1)
    answer = reply("Shop.")
    object.__setattr__(answer, "search_suggestions", "<div>suggestions</div>")
    run_all(committed, payer, FakeEngine(answer), FakeReader(said()))
    row = committed.execute("select raw ->> 'search_suggestions' from probe_runs").fetchone()
    assert row == ("<div>suggestions</div>",)


@pytest.fixture
def sharing(committed: Connection) -> Iterator[None]:
    """The shared cache on, for ChatGPT's answers. Put back afterwards: other tests expect off."""
    committed.execute("update engines set may_cache = true where id = 'chatgpt'")
    committed.execute("update feature_flags set enabled = true where key = 'shared_cache'")
    try:
        yield
    finally:
        committed.execute("delete from probe_runs where shared_answer_id is not null")
        committed.execute("delete from shared_answers")
        committed.execute("update feature_flags set enabled = false where key = 'shared_cache'")
        committed.execute("update engines set may_cache = false where id = 'chatgpt'")


def other_brand(connection: Connection, city: str = "Lahore") -> Payer:
    user = create_user(connection)
    brand = insert(
        connection, "brands", user_id=user, domain="rival.example", name="Rival", city=city,
        country="PK",
    )  # fmt: skip
    return Payer(user, brand)


def test_one_paid_answer_serves_the_same_question(
    committed: Connection, payer: Payer, sharing: None
) -> None:
    questions(committed, payer, 1)
    first = FakeEngine(reply("Try Shop or Rival.", "rival.example"))
    run_all(
        committed, payer, first, FakeReader(said("Shop", "Rival", tone="neutral", quote="Shop"))
    )
    rival = other_brand(committed)
    questions(committed, rival, 1)
    second = FakeEngine()  # Never asked: it has no answer to give.
    runs = queue_week(committed, rival.brand_id, "chatgpt", WEEK)
    measure(
        committed,
        runs[0],
        second,
        FakeReader(said("Shop", "Rival", tone="neutral", quote="Rival")),
        guard(committed),
    )  # type: ignore[arg-type]
    assert second.asked == []
    row = committed.execute(
        "select r.status, r.answer_text, r.model_id, r.shared_answer_id is not null, "
        "r.parsed_at is not null from probe_runs r where r.id = %s",
        (runs[0],),
    ).fetchone()
    assert row == ("succeeded", None, "m-1", True, True)
    # Sources are the answer's; "your website" is each brand's own.
    own = committed.execute(
        "select r.brand_id = %s, c.is_own from citations c join probe_runs r on r.id = c.run_id "
        "order by 1",
        (rival.brand_id,),
    ).fetchall()
    assert own == [(False, False), (True, True)]
    assert committed.execute(
        "select count(*) from llm_calls where purpose = 'probe'"
    ).fetchone() == (1,)


def test_the_cache_is_not_used_when_it_must_not_be(
    committed: Connection, payer: Payer, sharing: None
) -> None:
    questions(committed, payer, 1)
    run_all(
        committed,
        payer,
        FakeEngine(reply("Shop.")),
        FakeReader(said("Shop", tone="neutral", quote="Shop")),
    )
    for city, branded in (("Karachi", False), ("Lahore", True)):
        rival = other_brand(committed, city)
        questions(committed, rival, 1)
        committed.execute(
            "update prompts set is_branded = %s where brand_id = %s", (branded, rival.brand_id)
        )
        engine = FakeEngine(reply("Rival."))
        run_all_for = queue_week(committed, rival.brand_id, "chatgpt", WEEK)
        measure(
            committed,
            run_all_for[0],
            engine,
            FakeReader(said("Rival", tone="neutral", quote="Rival")),
            guard(committed),
        )  # type: ignore[arg-type]
        assert len(engine.asked) == 1, (city, branded)  # Another market, or the brand's own name.
    committed.execute("update feature_flags set enabled = false where key = 'shared_cache'")
    rival = other_brand(committed)
    questions(committed, rival, 1)
    engine = FakeEngine(reply("Rival."))
    run = queue_week(committed, rival.brand_id, "chatgpt", WEEK)[0]
    measure(
        committed,
        run,
        engine,
        FakeReader(said("Rival", tone="neutral", quote="Rival")),
        guard(committed),
    )  # type: ignore[arg-type]
    assert len(engine.asked) == 1  # The flag is off.


def test_an_engine_whose_terms_forbid_sharing_is_never_stored(
    committed: Connection, payer: Payer, sharing: None
) -> None:
    committed.execute("update engines set may_cache = false where id = 'chatgpt'")
    questions(committed, payer, 1)
    run_all(
        committed,
        payer,
        FakeEngine(reply("Shop.")),
        FakeReader(said("Shop", tone="neutral", quote="Shop")),
    )
    assert committed.execute("select count(*) from shared_answers").fetchone() == (0,)


def test_the_cache_follows_the_runs_week_not_the_clock(
    committed: Connection, payer: Payer, sharing: None
) -> None:
    """Found by the independent review: keyed on the clock's week, next week's run took this
    week's answer, and a run far from today lost its paid answer."""
    questions(committed, payer, 1)
    run_all(
        committed,
        payer,
        FakeEngine(reply("Shop.")),
        FakeReader(said("Shop", tone="neutral", quote="Shop")),
    )
    (prompt,) = committed.execute(
        "select id from prompts where brand_id = %s", (payer.brand_id,)
    ).fetchone()
    for week in (WEEK + timedelta(weeks=1), date(2027, 3, 1)):
        (run,) = committed.execute(
            "insert into probe_runs (brand_id, prompt_id, engine, week) "
            "values (%s, %s, 'chatgpt', %s) returning id",
            (payer.brand_id, prompt, week),
        ).fetchone()
        engine = FakeEngine(reply("Shop again."))
        measure(
            committed,
            run,
            engine,
            FakeReader(said("Shop", tone="neutral", quote="Shop")),
            guard(committed),
        )  # type: ignore[arg-type]
        assert len(engine.asked) == 1, week  # Another week: asked, not reused.
        assert committed.execute(
            "select r.status, s.week from probe_runs r "
            "join shared_answers s on s.id = r.shared_answer_id where r.id = %s",
            (run,),
        ).fetchone() == ("succeeded", week)
