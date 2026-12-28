"""The API from sign-in to results, against a real database. Jobs are recorded, not run."""

import json
import threading
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
import psycopg
import pytest
from conftest import AUTH_URL as URL
from conftest import SECRET, Jobs
from fastapi.testclient import TestClient
from kyro_api.crawler.crawl import CrawledPage, Report
from kyro_api.crawler.extract import extract
from kyro_api.crawler.progress import Tell
from kyro_api.measure.run import score_week
from kyro_api.pipeline import crawl, readiness
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import create_user, insert

Connection = psycopg.Connection[Any]


def token(user: UUID, *, secret: str = SECRET, algorithm: str = "HS256", **changes: Any) -> str:
    claims = {
        "sub": str(user), "aud": "authenticated", "role": "authenticated",
        "iss": f"{URL}/auth/v1", "exp": datetime.now(UTC) + timedelta(hours=1),
    } | changes  # fmt: skip
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, secret, algorithm)


def login(db: Connection, *, confirmed: bool = True) -> dict[str, str]:
    user = create_user(db)
    if confirmed:
        db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    return {"Authorization": f"Bearer {token(user)}"}


def code(response: Any) -> tuple[int, str]:
    return response.status_code, response.json()["detail"]["code"]


def create(api: TestClient, headers: dict[str, str], url: str = "shop.example.com") -> Any:
    response = api.post("/api/brands", json={"url": url}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


PROFILE = {"name": "Example Dental", "category": "dentists", "city": "Lahore", "country": "PK"}


def prepare(api: TestClient, headers: dict[str, str]) -> str:
    """A brand with a profile and questions."""
    path = f"/api/brands/{create(api, headers)['id']}"
    assert api.put(f"{path}/profile", json=PROFILE, headers=headers).status_code == 200
    return path


def test_every_route_needs_a_login(api: TestClient) -> None:
    paths = [
        (method.upper(), path)
        for path, item in api.app.openapi()["paths"].items()  # type: ignore[attr-defined]
        if path.startswith("/api/brands")
        for method in item
    ]
    assert len(paths) >= 12
    for method, path in paths:
        response = api.request(method, path.replace("{brand_id}", str(uuid4())))
        assert code(response) == (401, "not_signed_in"), (method, path)


@pytest.mark.parametrize(
    "changes",
    [
        {"secret": "another-secret-with-at-least-32-characters"},
        {"exp": datetime.now(UTC) - timedelta(minutes=1)},
        {"exp": None},
        {"aud": "other"},
        {"iss": "http://other.test/auth/v1"},
        {"iss": None},
        {"role": "service_role"},
        {"role": "anon"},
        {"role": None},
        {"is_anonymous": True},
        {"sub": "not-a-uuid"},
        {"algorithm": "HS512"},
        {"algorithm": "none", "secret": ""},
    ],
)
def test_other_tokens_are_refused(api: TestClient, db: Connection, changes: dict[str, Any]) -> None:
    user = create_user(db)
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    headers = {"Authorization": f"Bearer {token(user, **changes)}"}
    assert code(api.get("/api/brands", headers=headers)) == (401, "session_expired")


def test_unconfirmed_and_deleted_accounts_are_refused(api: TestClient, db: Connection) -> None:
    """BR-51: nothing is read or measured before the email address is confirmed."""
    headers = login(db, confirmed=False)
    response = api.post("/api/brands", json={"url": "shop.example.com"}, headers=headers)
    assert code(response) == (403, "email_not_verified")
    gone = {"Authorization": f"Bearer {token(uuid4())}"}
    assert code(api.get("/api/brands", headers=gone)) == (401, "session_expired")


def test_nobody_can_sign_in_without_the_settings(api: TestClient, settings: Settings) -> None:
    settings.supabase_url = ""
    headers = {"Authorization": f"Bearer {token(uuid4())}"}
    assert code(api.get("/api/brands", headers=headers)) == (503, "sign_in_unavailable")


def test_a_brand_belongs_to_one_account(api: TestClient, db: Connection, queue: Jobs) -> None:
    """NF-08 for the API."""
    owner, other = login(db), login(db)
    path = prepare(api, owner)
    for method, suffix, body in [
        ("GET", "", None), ("GET", "/crawl", None), ("POST", "/crawl", None),
        ("PUT", "/profile", PROFILE), ("GET", "/prompts", None),
        ("PUT", "/prompts", {"questions": ["Who is it?"]}), ("POST", "/measure", None),
        ("GET", "/scores", None), ("GET", "/results", None), ("GET", "/readiness", None),
    ]:  # fmt: skip
        response = api.request(method, path + suffix, json=body, headers=other)
        assert code(response) == (404, "brand_not_found"), suffix
    assert api.get("/api/brands", headers=other).json() == []


def test_creating_a_brand_starts_one_scan(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    brand = create(api, headers, "https://www.Shop.example.com/about?x=1")
    assert brand["domain"] == "shop.example.com"
    assert (brand["crawl"]["status"], brand["crawl"]["page_limit"]) == ("queued", 10)
    assert [job for job, _ in queue.sent] == ["kyro.crawl"]
    assert create(api, headers)["id"] == brand["id"]  # Again: the same brand, no second scan.
    assert len(queue.sent) == 1
    response = api.post(f"/api/brands/{brand['id']}/crawl", headers=headers)
    assert code(response) == (409, "already_scanning")


@pytest.mark.parametrize(
    "url", ["", "localhost", "http://127.0.0.1", "ftp://shop.example.com", "a b", "http://[::1]/"]
)
def test_addresses_that_are_not_public_sites(api: TestClient, db: Connection, url: str) -> None:
    response = api.post("/api/brands", json={"url": url}, headers=login(db))
    assert response.status_code in (400, 422)
    assert db.execute("select count(*) from brands where domain = %s", (url,)).fetchone() == (0,)


def test_back_replaces_an_address_until_it_is_measured(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    create(api, headers, "typo.example.com")
    path = prepare(api, headers)
    assert [b["domain"] for b in api.get("/api/brands", headers=headers).json()] == [
        "shop.example.com"
    ]
    assert api.post(f"{path}/measure", headers=headers).status_code == 202
    response = api.post("/api/brands", json={"url": "third.example.com"}, headers=headers)
    assert code(response) == (402, "brand_limit")
    assert response.json()["detail"]["required_plan"] == "agency"


def test_scans_are_limited_each_day_for_the_account(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    for number in range(5):
        create(api, headers, f"site{number}.example.com")
    response = api.post("/api/brands", json={"url": "site6.example.com"}, headers=headers)
    assert code(response) == (429, "scan_limit")
    # Nothing changed: the last brand is still there.
    assert api.get("/api/brands", headers=headers).json()[0]["domain"] == "site4.example.com"


def test_a_scan_that_cannot_start_is_shown_and_not_counted(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    queue.down = True
    brand = create(api, headers)
    assert brand["crawl"]["status"] == "failed"
    assert brand["crawl"]["error_code"] == "queue_unavailable"
    used = db.execute(
        "select count(*) from usage_events u join brands b on b.user_id = u.user_id "
        "where b.id = %s and released_at is null",
        (brand["id"],),
    ).fetchone()
    assert used == (0,)


def test_a_scan_that_was_lost_can_start_again(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    brand = create(api, headers)
    db.execute(
        "update crawls set created_at = now() - interval '1 hour' where brand_id = %s",
        (brand["id"],),
    )
    response = api.post(f"/api/brands/{brand['id']}/crawl", headers=headers)
    assert (response.status_code, response.json()["crawl"]["status"]) == (202, "queued")


def test_questions_come_from_the_profile_and_can_be_edited(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    from test_spot_checks import on_starter  # It imports this file.

    headers = login(db)
    path = prepare(api, headers)
    listed = api.get(f"{path}/prompts", headers=headers).json()
    texts = [question["text"] for question in listed["questions"]]
    assert (len(texts), listed["limit"], listed["can_measure"]) == (10, 10, True)
    assert texts[0] == "What are the best dentists in Lahore?"
    assert not any(question["is_branded"] for question in listed["questions"])

    moved = PROFILE | {"city": "Karachi"}
    api.put(f"{path}/profile", json=moved, headers=headers)
    texts = [q["text"] for q in api.get(f"{path}/prompts", headers=headers).json()["questions"]]
    assert len(texts) == 10
    assert all("Karachi" in text for text in texts)

    # Free asks these as they are; choosing and writing questions starts on Starter (FR-2.12).
    assert listed["can_edit"] is False
    refused = api.put(f"{path}/prompts", json={"questions": texts[:3]}, headers=headers)
    assert code(refused) == (402, "plan_required")
    on_starter(db, headers)
    assert api.get(f"{path}/prompts", headers=headers).json()["can_edit"] is True

    mine = ["Is Example Dental any good?", "Who fixes teeth?", "who fixes teeth"]
    saved = api.put(f"{path}/prompts", json={"questions": mine}, headers=headers).json()
    assert [(q["text"], q["is_branded"]) for q in saved["questions"]] == [
        ("Is Example Dental any good?", True),
        ("who fixes teeth", False),
    ]
    # The owner's list is not replaced by new suggestions.
    api.put(f"{path}/profile", json=PROFILE, headers=headers)
    assert len(api.get(f"{path}/prompts", headers=headers).json()["questions"]) == 2

    many = {"questions": [f"Question number {n}?" for n in range(16)]}
    assert code(api.put(f"{path}/prompts", json=many, headers=headers)) == (402, "question_limit")


def test_a_trial_that_ends_during_setup_asks_what_free_asks(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """Before the hourly sweep: the list and the measurement already fit the plan in force."""
    headers = login(db)
    path = prepare(api, headers)
    brand = path.rsplit("/", 1)[1]
    listed = api.get(f"{path}/prompts", headers=headers).json()["questions"]
    for n in range(5):
        insert(db, "prompts", brand_id=brand, text=f"extra {n}", normalized_text=f"extra {n}",
               is_branded=False, source="user", status="suggested")  # fmt: skip
    shown = api.get(f"{path}/prompts", headers=headers).json()["questions"]
    assert [q["id"] for q in shown] == [q["id"] for q in listed] and len(shown) == 10
    assert api.post(f"{path}/measure", headers=headers).status_code == 202
    counted = db.execute("select status, count(*) from prompts where brand_id = %s "
                         "group by status order by status", (brand,)).fetchall()  # fmt: skip
    assert counted == [("active", 10), ("paused", 5)]


def test_measuring_asks_each_question_once(api: TestClient, db: Connection, queue: Jobs) -> None:
    from test_spot_checks import on_starter  # It imports this file.

    headers = login(db)
    path = prepare(api, headers)
    queue.sent.clear()
    response = api.post(f"{path}/measure", headers=headers)
    assert (response.status_code, response.json()["status"]) == (202, "active")
    assert [job for job, _ in queue.sent] == ["kyro.measure"] * 10
    on_starter(db, headers)  # Free may not edit questions at all.
    for method, suffix, body in [
        ("PUT", "/prompts", {"questions": ["Who is it?"]}),
        ("PUT", "/profile", PROFILE),
    ]:
        response = api.request(method, path + suffix, json=body, headers=headers)
        assert code(response) == (409, "already_measured")
    db.execute("delete from subscriptions where user_id = "
               "(select user_id from brands where id = %s)", (path.split("/")[-1],))  # fmt: skip
    (score,) = api.get(f"{path}/scores", headers=headers).json()
    assert score["measured"] is None
    assert score["progress"]["waiting"] == 10

    # When everything is answered and read, starting again asks nothing.
    first = queue.sent[0][1]
    db.execute(
        "update probe_runs set status = 'succeeded', answer_text = 'x', model_id = 'm', "
        "answered_at = now(), parsed_at = now(), parser_version = 'v' where id <> %s "
        "and brand_id = %s",
        (first, path.split("/")[-1]),
    )
    db.execute("update probe_runs set status = 'failed', error_code = 'e' where id = %s", (first,))
    queue.sent.clear()
    api.post(f"{path}/measure", headers=headers)
    assert queue.sent == [("kyro.measure", first)]


def test_measuring_is_refused_when_it_cannot_work(
    api: TestClient, db: Connection, queue: Jobs, settings: Settings
) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    assert code(api.post(f"{path}/measure", headers=headers)) == (409, "profile_missing")
    api.put(f"{path}/profile", json=PROFILE, headers=headers)
    settings.openai_api_key = SecretStr("")
    assert code(api.post(f"{path}/measure", headers=headers)) == (503, "engine_unavailable")
    assert api.get(path, headers=headers).json()["status"] == "setup"
    assert api.get(f"{path}/scores", headers=headers).json() == []
    assert code(api.get(f"{path}/readiness", headers=headers)) == (404, "not_ready")


HOME = b"""<html><head><title>Dentists in Lahore</title>
<meta property="og:site_name" content="Example Dental"></head><body><h1>Dentists</h1>
<p>Example Dental is a dental clinic in Lahore. We fix teeth every day of the week for
families, children and older people, and we answer every question before we start.</p></body>"""


def embed(texts: Any) -> list[list[float]]:
    return [[1.0] + [0.0] * 383 for _ in texts]


def test_from_scan_to_readiness(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    crawl_id = UUID(queue.sent[0][1])

    def read(domain: str, limit: int, _: Tell) -> Report:
        assert (domain, limit) == ("shop.example.com", 10)
        page = CrawledPage(extract(f"https://{domain}/", HOME, "text/html"), 200, 0)
        return Report(site=domain, pages=[page])

    crawl(db, crawl_id, lambda: embed, read)
    brand = api.get(path, headers=headers).json()
    assert (brand["crawl"]["status"], brand["crawl"]["pages_read"]) == ("succeeded", 1)
    assert (brand["name"], brand["city"], brand["category"]) == ("Example Dental", "Lahore", None)

    api.put(f"{path}/profile", json=PROFILE, headers=headers)
    assert queue.sent[-1] == ("kyro.readiness", brand["id"])
    readiness(db, UUID(brand["id"]), lambda: embed)
    report = api.get(f"{path}/readiness", headers=headers).json()
    assert report["pages_read"] == 1
    assert report["score"] == pytest.approx(sum(check["points"] for check in report["checks"]))

    # A finished scan is not done twice.
    crawl(db, crawl_id, lambda: embed, lambda *_: pytest.fail("read again"))


@pytest.mark.parametrize("error", ["robots_blocked", "unreachable"])
def test_a_site_that_cannot_be_read_says_why(
    api: TestClient, db: Connection, queue: Jobs, error: Any
) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    crawl(db, UUID(queue.sent[0][1]), lambda: embed, lambda *_: Report(error=error))
    status = api.get(f"{path}/crawl", headers=headers).json()
    assert (status["status"], status["error_code"]) == ("failed", error)
    # The owner can go on by hand.
    assert api.put(f"{path}/profile", json=PROFILE, headers=headers).status_code == 200


def test_a_bug_during_the_scan_does_not_leave_it_running(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}"

    def read(*_: Any) -> Report:
        raise RuntimeError

    with pytest.raises(RuntimeError):
        crawl(db, UUID(queue.sent[0][1]), lambda: embed, read)
    assert api.get(path, headers=headers).json()["crawl"]["error_code"] == "internal_error"


def test_results_show_the_answers_behind_the_score(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    path = prepare(api, headers)
    brand = UUID(path.split("/")[-1])
    # Two questions are enough here.
    db.execute(
        "update prompts set status = 'removed' where id in (select id from prompts "
        "where brand_id = %s order by created_at, id offset 2)",
        (brand,),
    )
    api.post(f"{path}/measure", headers=headers)
    runs = [UUID(id) for job, id in queue.sent if job == "kyro.measure"]
    db.execute(
        "update probe_runs set status = 'succeeded', answer_text = 'Example Dental.', "
        "model_id = 'm-1', answered_at = now(), parsed_at = now(), parser_version = 'v' "
        "where id = %s",
        (runs[0],),
    )
    db.execute(
        "update probe_runs set status = 'failed', error_code = 'provider_timeout' where id = %s",
        (runs[1],),
    )
    insert(
        db, "mentions", brand_id=brand, run_id=runs[0], name="Example Dental", is_own=True, rank=1,
        sentiment="neutral",
    )  # fmt: skip
    insert(
        db, "citations", brand_id=brand, run_id=runs[0], position=1, url="https://list.example/",
        domain="list.example", is_own=False,
    )  # fmt: skip
    row = db.execute("select engine, week from probe_runs where id = %s", (runs[0],)).fetchone()
    assert row is not None
    assert row[0] == "gemini"  # Free measures on Gemini only (FR-10.1).
    score_week(db, brand, *row)

    (score,) = api.get(f"{path}/scores", headers=headers).json()
    assert (score["measured"], score["answers"], score["mentions"]) == (67, 1, 1)
    assert score["low"] < 67 <= score["high"]
    assert score["previous_model_id"] is None  # No earlier week: no model change to mark.
    assert (score["previous"], score["change"]) == (None, None)
    # UC-24: a change is named only when the bands do not overlap.
    for measured, low, high, change in ((60, 50, 70, "within_noise"), (2, 0, 5, "up")):
        db.execute("delete from scores where week < %s", (row[1],))
        db.execute(
            "insert into scores (brand_id, engine, week, measured, ci_low, ci_high, runs, "
            "mentions, model_id, config_version) values (%s, %s, %s, %s, %s, %s, 2, 0, 'm-0', 'v')",
            (brand, row[0], row[1] - timedelta(weeks=1), measured, low, high),
        )
        (score,) = api.get(f"{path}/scores", headers=headers).json()
        assert (score["change"], score["previous"]["measured"]) == (change, measured)
        assert score["previous_model_id"] == "m-0"
    assert score["progress"]["failed"] == 1
    assert score["progress"]["failure_codes"] == ["provider_timeout"]
    answered, failed = api.get(f"{path}/results", headers=headers).json()
    assert (answered["mentioned"], answered["rank"], answered["sentiment"]) == (True, 1, "neutral")
    assert [source["url"] for source in answered["sources"]] == ["https://list.example/"]
    assert (failed["mentioned"], failed["answer"]) == (None, None)  # Never shown as "not named".


def test_input_is_plain_text(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    for bad in ({"name": "a\x00b"}, {"name": " "}, {"country": "ZZ"}, {"extra": "x"}):
        response = api.put(f"{path}/profile", json=PROFILE | bad, headers=headers)
        assert response.status_code == 422, bad
    # Half a character, which JSON allows.
    response = api.put(
        f"{path}/profile",
        content=json.dumps(PROFILE | {"name": "a\ud800"}),
        headers=headers | {"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert "input" not in response.text


def test_adding_and_measuring_a_brand_wait_for_each_other(
    api: TestClient, db: Connection, queue: Jobs, database_url: str
) -> None:
    """Found by the independent review: at the same moment, they passed the limit of one brand."""
    headers = login(db)
    path = prepare(api, headers)
    requests = [(f"{path}/measure", None), ("/api/brands", {"url": "b.example.com"})]
    for route, body in requests:
        finished = threading.Event()

        def call(route: str = route, body: Any = body, finished: Any = finished) -> None:
            api.post(route, json=body, headers=headers)
            finished.set()

        with psycopg.connect(database_url) as other:
            other.execute(
                "select private.lock_account(user_id) from brands where id = %s",
                (path.split("/")[-1],),
            )
            thread = threading.Thread(target=call)
            thread.start()
            assert not finished.wait(0.5), route
        thread.join()
    (brand,) = api.get("/api/brands", headers=headers).json()
    assert (brand["domain"], brand["status"]) == ("shop.example.com", "active")


def test_answers_are_saved_while_the_customer_starts_again(
    api: TestClient, db: Connection, queue: Jobs, database_url: str
) -> None:
    """Found by the independent review: a deadlock lost answers that were already paid for."""
    headers = login(db)
    path = prepare(api, headers)
    api.post(f"{path}/measure", headers=headers)
    brand = path.split("/")[-1]
    (run,) = db.execute("select min(id::text) from probe_runs where brand_id = %s", (brand,))
    done = threading.Event()

    def start_again() -> None:
        while not done.is_set():
            assert api.post(f"{path}/measure", headers=headers).status_code == 202

    thread = threading.Thread(target=start_again)
    thread.start()
    try:
        with psycopg.connect(database_url, autocommit=True) as worker:
            for number in range(150):
                with worker.transaction():
                    worker.execute("update probe_runs set attempts = 1 where id = %s", run)
                    worker.execute(
                        "insert into citations (brand_id, run_id, position, url, domain, is_own) "
                        "values (%s, %s, %s, 'https://a.example/', 'a.example', false)",
                        (brand, run[0], number + 1),
                    )
    finally:
        done.set()
        thread.join()


def test_questions_that_cannot_be_sent_can_be_asked_again(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    path = prepare(api, headers)
    queue.down = True
    assert api.post(f"{path}/measure", headers=headers).status_code == 202
    (score,) = api.get(f"{path}/scores", headers=headers).json()
    assert score["progress"]["failure_codes"] == ["queue_unavailable"]
    queue.down = False
    queue.sent.clear()
    api.post(f"{path}/measure", headers=headers)
    assert len(queue.sent) == 10

    # The same for answers that could not be read.
    db.execute(
        "update probe_runs set status = 'succeeded', answer_text = 'a', raw = '{}', "
        "model_id = 'm', answered_at = now(), error_code = 'reading_invalid' where brand_id = %s",
        (path.split("/")[-1],),
    )
    queue.down = True
    api.post(f"{path}/measure", headers=headers)
    queue.down = False
    queue.sent.clear()
    api.post(f"{path}/measure", headers=headers)
    assert len(queue.sent) == 10
