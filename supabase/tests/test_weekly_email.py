"""The weekly email (FR-8.2, UC-24, BR-10, BR-27, D-083): when it is queued, what it says, and
that every condition is checked again when it is sent."""

from datetime import UTC, date, datetime
from typing import Any
from urllib.parse import parse_qs, urlparse
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from kyro_api import mail, weekly
from kyro_api.notifications import read_token
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import insert
from test_account_api import subscribe
from test_billing_emails import FakeResend, deliver

Connection = psycopg.Connection[Any]
KEY = "test-email-token-key"
WEEK = date(2026, 12, 14)
BEFORE = date(2026, 12, 7)
# Monday 21 December 2026, 09:00 in Karachi (UTC+5).
MONDAY = datetime(2026, 12, 21, 4, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def signing_key(settings: Settings) -> None:
    settings.email_token_key = SecretStr(KEY)
    settings.site_url = "https://kyro.test"


@pytest.fixture
def mailer(settings: Settings) -> tuple[FakeResend, mail.Resend]:
    settings.resend_api_key = SecretStr("re_test")
    settings.email_from = "Kyro <weekly@kyro.test>"
    fake = FakeResend()
    return fake, mail.Resend(settings, transport=httpx2.MockTransport(fake))


def owner(db: Connection, plan: str | None = "starter") -> tuple[UUID, str, UUID]:
    user, email = uuid4(), f"{uuid4().hex[:8]}@example.test"
    db.execute("insert into auth.users (id, email) values (%s, %s)", (user, email))
    db.execute("update profiles set timezone = 'Asia/Karachi' where id = %s", (user,))
    if plan:
        subscribe(db, user, plan)
    brand = insert(db, "brands", user_id=user, domain=f"d{uuid4().hex[:8]}.example",
                   name="Zed Shop", status="active")  # fmt: skip
    return user, email, brand


def score(db: Connection, brand: UUID, engine: str, week: date, measured: float, low: float,
          high: float, model: str = "m-1") -> None:  # fmt: skip
    insert(db, "scores", brand_id=brand, engine=engine, week=week, measured=measured,
           ci_low=low, ci_high=high, runs=20, mentions=round(measured / 5), model_id=model,
           config_version="test")  # fmt: skip


def queued(db: Connection, user: UUID) -> list[tuple[str, str]]:
    return db.execute(
        "select ref, status from email_log where user_id = %s and kind = 'weekly'", (user,)
    ).fetchall()


def test_the_week_is_due_from_monday_eight_to_tuesday_eight_local_time() -> None:
    karachi = "Asia/Karachi"
    assert weekly.due_week(datetime(2026, 12, 21, 2, 59, tzinfo=UTC), karachi) is None  # 07:59
    assert weekly.due_week(datetime(2026, 12, 21, 3, 0, tzinfo=UTC), karachi) == WEEK  # 08:00
    assert weekly.due_week(datetime(2026, 12, 22, 2, 59, tzinfo=UTC), karachi) == WEEK
    assert weekly.due_week(datetime(2026, 12, 22, 3, 0, tzinfo=UTC), karachi) is None
    assert weekly.due_week(MONDAY, "Not/AZone") is None  # UTC: 04:00, before 08:00.


def test_queued_once_per_brand_and_week(db: Connection, settings: Settings) -> None:
    user, _, brand = owner(db)
    score(db, brand, "chatgpt", WEEK, 40, 30, 50)
    weekly.queue_weekly(db, settings, now=MONDAY)
    weekly.queue_weekly(db, settings, now=MONDAY)
    assert queued(db, user) == [(f"{brand}:{WEEK.isoformat()}", "queued")]


@pytest.mark.parametrize("case", ["free", "switch_off", "bounced", "never_measured", "no_key"])
def test_not_queued_when_it_must_not_be_sent(db: Connection, settings: Settings,
                                             case: str) -> None:  # fmt: skip
    user, _, brand = owner(db, None if case == "free" else "starter")
    if case != "never_measured":
        score(db, brand, "chatgpt", WEEK, 40, 30, 50)
    if case == "switch_off":
        insert(db, "notification_preferences", user_id=user, weekly_email=False)
    if case == "bounced":
        db.execute("insert into notification_preferences (user_id, undeliverable, "
                   "undeliverable_at) values (%s, 'bounced', now())", (user,))  # fmt: skip
    if case == "no_key":
        settings.email_token_key = SecretStr("")
    weekly.queue_weekly(db, settings, now=MONDAY)
    assert queued(db, user) == []


def test_the_email_reports_the_stored_scores_with_their_bands(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    user, email, brand = owner(db)
    score(db, brand, "chatgpt", BEFORE, 30, 20, 40)
    score(db, brand, "chatgpt", WEEK, 35, 25, 45)  # Bands overlap: within noise.
    score(db, brand, "perplexity", BEFORE, 10, 5, 15)
    score(db, brand, "perplexity", WEEK, 60, 50, 70, model="m-2")  # Beyond noise, new model.
    insert(db, "tasks", brand_id=brand, module="improve_pages", source="scan",
           title="Add your prices to the services page", priority="high",
           why='["No prices found"]', dedupe_key=uuid4().hex)  # fmt: skip
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    text = sent["text"]
    assert sent["subject"] == "Kyro weekly: Zed Shop, week of 14 December 2026"
    assert sent["tags"] == [{"name": "category", "value": "weekly"}]
    assert "ChatGPT: 35% (95% band 25% to 45%). Within noise of the previous week (30%)." in text
    assert "Perplexity: 60% (95% band 50% to 70%). Up from 10%, beyond the noise." in text
    assert "changed its model this week" in text
    assert "Gemini: not updated this week" in text  # In the plan, but no score.
    assert "Claude" not in text  # Not in the Starter plan.
    assert "1. Add your prices to the services page (High priority)" in text
    assert "No visible change yet" not in text  # One engine moved.
    assert "promises no ranking" in text
    # One-click unsubscribe (RFC 8058) in the headers and the footer, signed for this account.
    headers = sent["headers"]
    assert headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    link = headers["List-Unsubscribe"].strip("<>")
    assert link.startswith("https://kyro.test/unsubscribe/one-click?token=")
    token = parse_qs(urlparse(link).query)["token"][0]
    assert read_token(KEY, token) == (user, "weekly_email")
    assert f"https://kyro.test/unsubscribe?token={token}" in text
    assert queued(db, user) == [(f"{brand}:{WEEK.isoformat()}", "sent")]


def test_no_visible_change_is_said_plainly(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    _, email, brand = owner(db)
    score(db, brand, "chatgpt", BEFORE, 30, 20, 40)
    score(db, brand, "chatgpt", WEEK, 32, 22, 42)
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    assert "No visible change yet" in sent["text"]
    assert "No open fixes right now." in sent["text"]


@pytest.mark.parametrize("case", ["switch_off", "complained", "downgraded", "unmeasured_week"])
def test_conditions_are_checked_again_when_sending(
    db: Connection, database_url: str, settings: Settings,
    mailer: tuple[FakeResend, mail.Resend], case: str,
) -> None:  # fmt: skip
    fake, sender = mailer
    user, email, brand = owner(db)
    score(db, brand, "chatgpt", BEFORE if case == "unmeasured_week" else WEEK, 40, 30, 50)
    ref = f"{brand}:{WEEK.isoformat()}"
    db.execute("insert into email_log (user_id, kind, idempotency_key, ref) "
               "values (%s, 'weekly', %s, %s)", (user, f"weekly:{ref}", ref))  # fmt: skip
    if case == "switch_off":
        insert(db, "notification_preferences", user_id=user, weekly_email=False)
    if case == "complained":
        db.execute("insert into notification_preferences (user_id, undeliverable, "
                   "undeliverable_at) values (%s, 'complained', now())", (user,))  # fmt: skip
    if case == "downgraded":
        db.execute("update subscriptions set status = 'ended', current_period_end = now() "
                   "where user_id = %s", (user,))  # fmt: skip
    deliver(database_url, sender, settings)
    assert [m for m in fake.sent if m["to"] == [email]] == []
    assert queued(db, user) == [(ref, "suppressed")]


def test_competitors_and_verdicts_come_from_the_stored_rows(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    _, email, brand = owner(db)
    score(db, brand, "chatgpt", WEEK, 40, 30, 50)
    rival = insert(db, "competitors", brand_id=brand, domain="rival.example", name="Rival")
    panel = {"engines": ["chatgpt", "gemini"], "config_version": "t",
             "answered_through": MONDAY}  # fmt: skip
    for competitor, week, k in [(None, BEFORE, 10), (None, WEEK, 12), (rival, BEFORE, 2),
                                (rival, WEEK, 30)]:  # fmt: skip
        insert(db, "sov_snapshots", brand_id=brand, competitor_id=competitor, engine=None,
               week=week, k=k, n=40, questions=20, **panel)  # fmt: skip
    change = insert(db, "change_sets", brand_id=brand)
    insert(db, "verdicts", brand_id=brand, change_set_id=change, week=WEEK, snapshots=1, tests=1,
           evidence="before_after", verdict="too_early", reason="few_snapshots",
           changed_questions=2, changed_before_k=1,
           changed_before_n=8, changed_after_k=2, changed_after_n=8, level=0.95,
           engines=["chatgpt"], model_changed=False, method="t")  # fmt: skip
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    text = sent["text"]
    assert "- You: 30% share of voice, within noise of the previous week." in text
    assert "- Rival: 75% share of voice, up 70 points, beyond the noise." in text
    assert "- A change you published: Too early to tell." in text


def test_a_dst_week_and_a_score_weeks_old_are_handled_honestly(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    # London moves to summer time on Sunday 28 March 2027: 08:00 on Monday is 07:00 UTC.
    assert weekly.due_week(datetime(2027, 3, 29, 6, 59, tzinfo=UTC), "Europe/London") is None
    assert weekly.due_week(datetime(2027, 3, 29, 7, 0, tzinfo=UTC), "Europe/London") == date(
        2027, 3, 22
    )
    fake, sender = mailer
    _, email, brand = owner(db)
    score(db, brand, "chatgpt", date(2026, 11, 9), 10, 5, 15)  # Five weeks earlier: not compared.
    score(db, brand, "chatgpt", WEEK, 60, 50, 70)
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    assert (
        "ChatGPT: 60% (95% band 50% to 70%). No score the week before to compare with."
        in sent["text"]
    )
    assert "Up from" not in sent["text"] and "No visible change yet" not in sent["text"]


def test_unfinished_runs_wait_then_the_email_goes_with_not_updated(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    user, email, brand = owner(db)
    score(db, brand, "chatgpt", WEEK, 40, 30, 50)
    prompt = insert(db, "prompts", brand_id=brand, text="best shop", normalized_text="best shop",
                    is_branded=False, source="user", status="active",
                    activated_at=MONDAY)  # fmt: skip
    insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="gemini", week=WEEK,
           status="queued")  # fmt: skip
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    assert [m for m in fake.sent if m["to"] == [email]] == []
    assert queued(db, user) == [(f"{brand}:{WEEK.isoformat()}", "queued")]  # Waits (NotYet).
    db.execute("update email_log set created_at = now() - interval '25 hours', "
               "next_attempt_at = now() where user_id = %s", (user,))  # fmt: skip
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    assert "Gemini: not updated this week" in sent["text"]


@pytest.mark.parametrize("case", ["archived", "no_key"])
def test_an_archived_brand_or_a_missing_key_sends_nothing(
    db: Connection, database_url: str, settings: Settings,
    mailer: tuple[FakeResend, mail.Resend], case: str,
) -> None:  # fmt: skip
    fake, sender = mailer
    user, email, brand = owner(db)
    score(db, brand, "chatgpt", WEEK, 40, 30, 50)
    weekly.queue_weekly(db, settings, now=MONDAY)
    if case == "archived":
        db.execute(
            "update brands set status = 'archived', archived_at = now() where id = %s", (brand,)
        )
    else:
        settings.email_token_key = SecretStr("")
    deliver(database_url, sender, settings)
    assert [m for m in fake.sent if m["to"] == [email]] == []
    assert queued(db, user) == [(f"{brand}:{WEEK.isoformat()}", "suppressed")]


def test_a_brand_name_cannot_break_the_subject(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    _, email, brand = owner(db)
    db.execute("update brands set name = %s where id = %s", ("Zed\r\nBcc: x\tShop", brand))
    score(db, brand, "chatgpt", WEEK, 40, 30, 50)
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    assert sent["subject"] == "Kyro weekly: Zed Bcc: x Shop, week of 14 December 2026"


def cited(db: Connection, brand: UUID, week: date, domains: list[str], run_no: int = 1) -> None:
    prompt = insert(db, "prompts", brand_id=brand, text=f"q{uuid4().hex[:6]}",
                    normalized_text=f"q{uuid4().hex[:6]}", is_branded=False, source="user",
                    status="active", activated_at=MONDAY)  # fmt: skip
    run = insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="chatgpt",
                 week=week, run_no=run_no, status="succeeded", model_id="m-1",
                 answered_at=MONDAY, parsed_at=MONDAY, parser_version="t",
                 answer_text="An answer.")  # fmt: skip
    for position, domain in enumerate(domains, 1):
        insert(db, "citations", brand_id=brand, run_id=run, position=position,
               url=f"https://{domain}/page", domain=domain)  # fmt: skip


def test_sources_compare_the_first_runs_of_two_weeks(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    _, email, brand = owner(db)
    score(db, brand, "chatgpt", BEFORE, 30, 20, 40)
    score(db, brand, "chatgpt", WEEK, 32, 22, 42)
    cited(db, brand, BEFORE, ["old.example", "kept.example"])
    cited(db, brand, WEEK, ["kept.example", "new.example"])
    cited(db, brand, WEEK, ["rerun.example"], run_no=2)  # A re-run is not the weekly panel.
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    text = sent["text"]
    assert "Sources the engines cited:" in text
    assert "Cited for the first time: new.example." in text
    assert "No longer cited: old.example." in text
    assert "kept.example" not in text
    assert "rerun.example" not in text


def test_no_sources_section_in_the_first_week_with_citations(
    db: Connection, database_url: str, settings: Settings, mailer: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = mailer
    _, email, brand = owner(db)
    score(db, brand, "chatgpt", WEEK, 32, 22, 42)
    cited(db, brand, WEEK, ["new.example"])  # Nothing the week before to compare with.
    weekly.queue_weekly(db, settings, now=MONDAY)
    deliver(database_url, sender, settings)
    [sent] = [m for m in fake.sent if m["to"] == [email]]
    assert "Sources the engines cited:" not in sent["text"]
    assert "new.example" not in sent["text"]
