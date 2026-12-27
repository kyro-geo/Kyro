"""Sign-up: the name, the accepted terms, the human check and one free scan for each website
(FR-10.1, BR-51, D-113)."""

import threading
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.errors import problem
from kyro_api.human_check import get_human_check
from kyro_api.terms import TERMS_VERSION
from seed import create_user, insert
from test_agency import agency
from test_brands_api import code, token

Connection = psycopg.Connection[Any]
pytestmark = pytest.mark.free_scan


def person(db: Connection, **metadata: str) -> tuple[UUID, dict[str, str]]:
    user = create_user(db, **metadata)
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    return user, {"Authorization": f"Bearer {token(user)}"}


def site() -> str:
    return f"shop-{uuid4().hex[:10]}.example.com"


def add(api: TestClient, headers: dict[str, str], url: str, **body: Any) -> Any:
    return api.post("/api/brands", json={"url": url} | body, headers=headers)


def accepted(db: Connection, user: UUID) -> list[str]:
    rows = db.execute("select terms_version from terms_acceptances where user_id = %s", (user,))
    return [row[0] for row in rows.fetchall()]


# The profile ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("typed", "stored"),
    [
        ("Ayesha Khan", "Ayesha Khan"),
        ("  عائشہ خان ", "عائشہ خان"),
        ("Line\nbreak\u0007", "Linebreak"),
        ("   ", None),
        ("x" * 300, "x" * 200),
    ],
)
def test_the_full_name_becomes_the_profile_name(
    db: Connection, typed: str, stored: str | None
) -> None:
    user = create_user(db, full_name=typed)
    row = db.execute("select display_name from profiles where id = %s", (user,)).fetchone()
    assert row == (stored,)


def test_the_accepted_terms_are_stored_and_nonsense_never_stops_a_sign_up(db: Connection) -> None:
    assert accepted(db, create_user(db, terms_version=TERMS_VERSION)) == [TERMS_VERSION]
    for value in ("yes", "", "2026-12-25; drop table profiles", "x" * 5000):
        assert accepted(db, create_user(db, terms_version=value)) == []
    # Google and GitHub send a name and no terms.
    assert accepted(db, create_user(db, full_name="A", name="A", avatar_url="x")) == []


def test_a_customer_reads_the_record_but_cannot_write_it(db: Connection) -> None:
    user, _ = person(db)
    other, _ = person(db)
    with db.transaction(force_rollback=True):
        db.execute("select set_config('request.jwt.claim.sub', %s, true)", (str(user),))
        db.execute("set local role kyro_user")
        rows = db.execute("select user_id from terms_acceptances").fetchall()
        assert rows == [(user,)]
        for statement in (
            "insert into terms_acceptances (user_id, terms_version) values (%s, '2020-01-01')",
            "update terms_acceptances set terms_version = '2020-01-01' where user_id = %s",
            "delete from terms_acceptances where user_id = %s",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), db.transaction():
                db.execute(statement, (user,))
    assert accepted(db, other) == [TERMS_VERSION]


# The terms in setup -----------------------------------------------------------------------


def test_an_account_without_the_terms_accepts_them_in_setup(
    api: TestClient, db: Connection
) -> None:
    user, headers = person(db, full_name="From Google")
    profile = api.get("/api/account/profile", headers=headers).json()
    assert (profile["terms_accepted"], profile["display_name"]) == (False, "From Google")
    assert code(add(api, headers, site())) == (409, "terms_not_accepted")
    assert api.get("/api/brands", headers=headers).json() == []
    assert add(api, headers, site(), accept_terms=True).status_code == 201
    assert accepted(db, user) == [TERMS_VERSION]
    assert api.get("/api/account/profile", headers=headers).json()["terms_accepted"] is True


# The human check --------------------------------------------------------------------------


@pytest.fixture
def tokens(api: TestClient) -> list[str | None]:
    """Only the token "person" passes, as Cloudflare would decide."""
    seen: list[str | None] = []

    def check(value: str | None) -> None:
        seen.append(value)
        if value != "person":
            raise problem(400, "human_check_failed", "no")

    api.app.dependency_overrides[get_human_check] = lambda: check  # type: ignore[attr-defined]
    return seen


def test_a_free_scan_needs_the_human_check(
    api: TestClient, db: Connection, queue: Any, tokens: list[str | None]
) -> None:
    _, headers = person(db)
    url = site()
    assert code(add(api, headers, url)) == (400, "human_check_failed")
    assert code(add(api, headers, url, human_proof="robot")) == (400, "human_check_failed")
    assert (queue.sent, api.get("/api/brands", headers=headers).json()) == ([], [])
    assert add(api, headers, url, human_proof="person").status_code == 201
    assert tokens == [None, "robot", "person"]


def test_a_paid_plan_needs_no_human_check(
    api: TestClient, db: Connection, tokens: list[str | None]
) -> None:
    _, headers = agency(db)
    profile = api.get("/api/account/profile", headers=headers).json()
    assert profile["needs_human_check"] is False
    assert add(api, headers, site()).status_code == 201
    assert tokens == []


# One free scan for each website -------------------------------------------------------------


def test_a_second_account_gets_no_free_scan_of_the_same_website(
    api: TestClient, db: Connection, queue: Any
) -> None:
    _, first = person(db)
    second_user, second = person(db)
    url = site()
    assert add(api, first, url).status_code == 201
    sent = list(queue.sent)
    refused = add(api, second, f"https://www.{url}/about")
    assert code(refused) == (402, "free_scan_used")
    assert refused.json()["detail"]["required_plan"] == "starter"
    assert queue.sent == sent
    assert api.get("/api/brands", headers=second).json() == []
    # The refusal used nothing up: the account's own website still gets its scan. It is on Free,
    # because no plan starts without a payment (D-138).
    assert add(api, second, site()).status_code == 201
    row = db.execute("select count(*) from subscriptions where user_id = %s", (second_user,))
    assert row.fetchone() == (0,)


def test_the_first_account_may_come_back_to_its_website(api: TestClient, db: Connection) -> None:
    _, headers = person(db)
    first, other = site(), site()
    for url in (first, other, first):  # "Back" in setup, twice.
        assert add(api, headers, url).status_code == 201


def read_a_page(db: Connection, url: str) -> None:
    crawl = db.execute(
        "select c.id, c.brand_id from crawls c join brands b on b.id = c.brand_id "
        "where b.domain = %s order by c.created_at desc limit 1",
        (url,),
    ).fetchone()
    assert crawl is not None
    page = insert(db, "pages", brand_id=crawl[1], url=f"https://{url}/")
    insert(db, "page_diagnostics", brand_id=crawl[1], crawl_id=crawl[0], page_id=page)


def test_an_address_that_was_never_read_is_free_again_after_back(
    api: TestClient, db: Connection
) -> None:
    _, headers = person(db)
    mistyped, scanned = site(), site()
    assert add(api, headers, mistyped).status_code == 201
    assert add(api, headers, scanned).status_code == 201  # "Back", with the right address.
    read_a_page(db, scanned)
    assert add(api, headers, site()).status_code == 201
    _, owner = person(db)
    assert add(api, owner, mistyped).status_code == 201
    _, other = person(db)
    assert code(add(api, other, scanned)) == (402, "free_scan_used")


def test_going_back_never_frees_another_accounts_website(api: TestClient, db: Connection) -> None:
    """A customer who paid added a website that had its free scan, and now has no paid plan."""
    url = site()
    _, first = person(db)
    assert add(api, first, url).status_code == 201
    user, headers = person(db)
    insert(db, "brands", user_id=user, domain=url)
    assert add(api, headers, site()).status_code == 201
    _, third = person(db)
    assert code(add(api, third, url)) == (402, "free_scan_used")


def test_one_free_account_cannot_use_up_the_free_scan_of_many_websites(
    api: TestClient, db: Connection
) -> None:
    _, headers = person(db)
    for _ in range(3):
        url = site()
        assert add(api, headers, url).status_code == 201
        read_a_page(db, url)
    assert code(add(api, headers, site())) == (402, "free_scans_used")
    assert add(api, headers, url).status_code == 201  # Its own website still opens.


def test_a_paid_plan_may_scan_a_website_that_had_its_free_scan(
    api: TestClient, db: Connection
) -> None:
    url = site()
    _, free = person(db)
    _, paid = agency(db)
    assert add(api, free, url).status_code == 201
    assert add(api, paid, url).status_code == 201


def test_deleting_the_account_does_not_give_the_website_a_second_free_scan(
    api: TestClient, db: Connection
) -> None:
    url = site()
    user, headers = person(db)
    assert add(api, headers, url).status_code == 201
    db.execute("delete from auth.users where id = %s", (user,))
    _, again = person(db)
    assert code(add(api, again, url)) == (402, "free_scan_used")


def test_two_accounts_at_once_get_one_free_scan(api: TestClient, db: Connection) -> None:
    url = site()
    people = [person(db)[1] for _ in range(4)]
    start = threading.Barrier(len(people))
    results: list[int] = [0] * len(people)

    def go(index: int) -> None:
        start.wait(timeout=30)
        results[index] = add(api, people[index], url).status_code

    threads = [threading.Thread(target=go, args=(i,)) for i in range(len(people))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [201, 402, 402, 402]


# The migration ----------------------------------------------------------------------------


def test_the_migration_keeps_what_the_new_form_sent_before_it(connection: Connection) -> None:
    file = Path(__file__).parent.parent / "migrations/20261227100000_sign_up.sql"
    backfill = file.read_text("utf-8").split("before this migration.", 1)[1]
    new = create_user(connection, full_name="Ayesha Khan", terms_version=TERMS_VERSION)
    named = create_user(connection, full_name="Google Name", terms_version="")
    old = create_user(connection, terms_version="")
    connection.execute("update profiles set display_name = null where id = %s", (new,))
    connection.execute("update profiles set display_name = 'Own' where id = %s", (named,))
    connection.execute("delete from terms_acceptances where user_id = %s", (new,))
    connection.execute(backfill.split("-- Every website", 1)[0])
    names = {
        user: connection.execute(
            "select display_name from profiles where id = %s", (user,)
        ).fetchone()
        for user in (new, named, old)
    }
    assert names == {new: ("Ayesha Khan",), named: ("Own",), old: (None,)}
    assert [accepted(connection, user) for user in (new, named, old)] == [[TERMS_VERSION], [], []]


def test_the_migration_marks_websites_scanned_before_it(connection: Connection) -> None:
    file = Path(__file__).parent.parent / "migrations/20261227100000_sign_up.sql"
    backfill = file.read_text("utf-8").split("-- Every website that was scanned before", 1)[1]
    user = create_user(connection)
    url = site()
    insert(connection, "brands", user_id=user, domain=url)
    count = "select count(*) from one_time_claims where kind = 'free_scan_domain' and value_hash = "
    hashed = "encode(sha256(convert_to(%s, 'UTF8')), 'hex')"
    assert connection.execute(count + hashed, (url,)).fetchone() == (0,)
    for _ in range(2):  # Running it again changes nothing.
        connection.execute("-- " + backfill)
        assert connection.execute(count + hashed, (url,)).fetchone() == (1,)
