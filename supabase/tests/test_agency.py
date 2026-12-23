"""Agency brands: up to 5 brands, one pool of questions and one pool of credits for the account,
the switcher's list and deleting a brand (FR-10.13, BR-47, Algorithm 14, FT-100, FT-113, D-093).

Every limit comes from the plans table. The pools are counted for the account under its locks,
so requests for different brands at the same moment cannot pass them together.
"""

import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
from fastapi import HTTPException
from fastapi.testclient import TestClient
from kyro_api import credits
from kyro_api.entitlements import load
from psycopg.types.json import Jsonb
from seed import create_user, insert
from test_brands_api import PROFILE, code, token

Connection = psycopg.Connection[Any]


def agency(db: Connection, plan: str = "agency") -> tuple[UUID, dict[str, str]]:
    user = create_user(db)
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    now = datetime.now(UTC)
    insert(
        db, "subscriptions", user_id=user, plan_id=plan, status="active", provider="stripe",
        currency="USD", period="month", current_period_start=now - timedelta(days=3),
        current_period_end=now + timedelta(days=27),
    )  # fmt: skip
    return user, {"Authorization": f"Bearer {token(user)}"}


def limit(db: Connection, plan: str, metric: str) -> int:
    row = db.execute("select (limits ->> %s)::int from plans where id = %s", (metric, plan))
    found = row.fetchone()
    assert found is not None
    number: int = found[0]
    return number


def site() -> str:
    return f"brand-{uuid4().hex[:10]}.example.com"


def add(api: TestClient, headers: dict[str, str], url: str | None = None, **body: Any) -> Any:
    return api.post("/api/brands", json={"url": url or site()} | body, headers=headers)


def at_once(count: int, action: Callable[[int], Any]) -> list[Any]:
    results: list[Any] = [None] * count
    start = threading.Barrier(count)

    def one(index: int) -> None:
        start.wait(timeout=30)
        results[index] = action(index)

    threads = [threading.Thread(target=one, args=(i,)) for i in range(count)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return results


def live(db: Connection, user: UUID) -> int:
    row = db.execute(
        "select count(*) from brands where user_id = %s and archived_at is null", (user,)
    ).fetchone()
    return int(row[0]) if row else 0


# Brands ------------------------------------------------------------------------------------


def test_agency_adds_a_brand_while_another_is_still_in_setup(
    api: TestClient, db: Connection
) -> None:
    user, headers = agency(db)
    first = add(api, headers).json()
    second = add(api, headers).json()
    assert first["status"] == second["status"] == "setup"
    assert live(db, user) == 2


def test_back_replaces_only_the_brand_being_set_up(api: TestClient, db: Connection) -> None:
    _, headers = agency(db)
    kept = add(api, headers).json()
    typo = add(api, headers).json()
    fixed = add(api, headers, replaces=typo["id"]).json()
    listed = {b["id"] for b in api.get("/api/brands", headers=headers).json()}
    assert listed == {kept["id"], fixed["id"]}


def test_back_never_replaces_a_measured_brand(api: TestClient, db: Connection) -> None:
    user, headers = agency(db)
    measured = add(api, headers).json()
    db.execute("update brands set status = 'active' where id = %s", (measured["id"],))
    add(api, headers, replaces=measured["id"])
    assert live(db, user) == 2


def test_a_sixth_brand_is_refused(api: TestClient, db: Connection) -> None:
    user, headers = agency(db)
    brands = limit(db, "agency", "brands")
    for _ in range(brands):
        assert add(api, headers).status_code == 201
    refused = add(api, headers)
    assert code(refused) == (429, "brand_limit")  # No plan has more brands.
    assert live(db, user) == brands


def test_brands_added_at_once_never_pass_the_limit(
    api: TestClient, db: Connection, database_url: str
) -> None:
    user, headers = agency(db)
    brands = limit(db, "agency", "brands")
    for _ in range(brands - 2):
        add(api, headers)
    results = at_once(6, lambda _: add(api, headers).status_code)
    assert sorted(results).count(201) == 2
    assert live(db, user) == brands


def test_pro_cannot_add_a_second_brand(api: TestClient, db: Connection) -> None:
    _, headers = agency(db, "pro")
    measured = add(api, headers).json()
    db.execute("update brands set status = 'active' where id = %s", (measured["id"],))
    refused = add(api, headers)
    assert code(refused) == (402, "brand_limit")
    assert refused.json()["detail"]["required_plan"] == "agency"


# The question pool --------------------------------------------------------------------------


def _with_profile(api: TestClient, headers: dict[str, str]) -> str:
    path = f"/api/brands/{add(api, headers).json()['id']}"
    assert api.put(f"{path}/profile", json=PROFILE, headers=headers).status_code == 200
    return path


def _questions(count: int, tag: str) -> list[str]:
    return [f"Who is the best dentist for {tag} case {n}?" for n in range(count)]


def test_questions_are_one_pool_across_brands(api: TestClient, db: Connection) -> None:
    """FT-100: active questions are counted across brands; pausing one frees a slot."""
    user, headers = agency(db)
    pool = limit(db, "agency", "questions")
    first, second = _with_profile(api, headers), _with_profile(api, headers)
    ok = api.put(
        f"{first}/prompts", json={"questions": _questions(pool - 10, "a")}, headers=headers
    )
    assert ok.status_code == 200, ok.text
    too_many = api.put(
        f"{second}/prompts", json={"questions": _questions(11, "b")}, headers=headers
    )
    assert code(too_many)[1] == "question_limit"
    fits = api.put(f"{second}/prompts", json={"questions": _questions(10, "b")}, headers=headers)
    assert fits.status_code == 200, fits.text
    overview = api.get("/api/account/brands", headers=headers).json()
    assert overview["questions"] == {"used": pool, "limit": pool}
    # A paused question frees a slot in the pool.
    db.execute(
        "update prompts set status = 'paused', pause_reason = 'user' where id = "
        "(select p.id from prompts p join brands b on b.id = p.brand_id "
        "where b.user_id = %s and p.status in ('suggested', 'active') limit 1)",
        (user,),
    )
    assert api.get("/api/account/brands", headers=headers).json()["questions"]["used"] == pool - 1


def test_two_brands_cannot_fill_the_pool_at_the_same_moment(
    api: TestClient, db: Connection
) -> None:
    _, headers = agency(db)
    pool = limit(db, "agency", "questions")
    paths = [_with_profile(api, headers) for _ in range(2)]
    # Each request alone fits; both together would pass the pool.
    each = pool // 2 + 5
    results = at_once(
        2,
        lambda i: (
            api.put(
                f"{paths[i]}/prompts", json={"questions": _questions(each, str(i))}, headers=headers
            ).status_code
        ),
    )
    assert sorted(results)[0] == 200
    assert sorted(results)[1] in (402, 429)
    used = api.get("/api/account/brands", headers=headers).json()["questions"]["used"]
    assert used <= pool


# The credit pool ----------------------------------------------------------------------------


def test_credits_are_one_pool_across_brands(database_url: str, db: Connection) -> None:
    """Rewrites for five brands at once draw on one balance and never spend more than it."""
    user, _ = agency(db)
    brands = [insert(db, "brands", user_id=user, domain=site()) for _ in range(5)]
    # A smaller allowance than the plan's, as the team can set for one account, keeps the number
    # of connections low. The pool works the same at any size.
    balance = 21
    insert(db, "entitlement_overrides", user_id=user, key="credits_month", value=Jsonb(balance),
           reason="test", expires_at=datetime.now(UTC) + timedelta(days=1))  # fmt: skip
    credits.ensure_monthly_credits(db, load(db, user))
    cost = 2  # rewrite_section, from the credit_costs table.
    clicks = balance // cost + 5

    def click(index: int) -> str:
        with psycopg.connect(database_url, autocommit=True) as connection:
            try:
                credits.run_metered(
                    connection, load(connection, user), brand_id=brands[index % 5],
                    action="rewrite_section", quantity=1, key=str(uuid4()),
                    generate=lambda: "draft", save=lambda c, r: None,
                )  # fmt: skip
                return "delivered"
            except HTTPException as refused:
                return str(refused.detail["code"])

    outcomes = at_once(clicks, click)
    assert outcomes.count("delivered") == balance // cost
    assert outcomes.count("no_credits") == clicks - balance // cost
    row = db.execute("select private.available_credits(%s)", (user,)).fetchone()
    assert row == (balance % cost,)


# The overview and deleting ------------------------------------------------------------------


def test_the_overview_lists_only_the_accounts_brands(api: TestClient, db: Connection) -> None:
    _, headers = agency(db)
    mine = add(api, headers).json()
    _, other = agency(db)
    add(api, other)
    overview = api.get("/api/account/brands", headers=headers).json()
    assert [b["id"] for b in overview["brands"]] == [mine["id"]]
    assert overview["brand_slots"] == {"used": 1, "limit": limit(db, "agency", "brands")}
    assert overview["brands"][0]["measured"] is False  # "first measurement in progress"


def test_deleting_needs_the_exact_domain(api: TestClient, db: Connection) -> None:
    user, headers = agency(db)
    url = site()
    brand = add(api, headers, url).json()
    wrong = api.post(f"/api/brands/{brand['id']}/delete", json={"domain": "other.example"},
                     headers=headers)  # fmt: skip
    assert code(wrong) == (400, "domain_mismatch")
    assert live(db, user) == 1
    done = api.post(f"/api/brands/{brand['id']}/delete", json={"domain": f"https://www.{url}/"},
                    headers=headers)  # fmt: skip
    assert done.status_code == 204, done.text
    assert live(db, user) == 0
    reason = db.execute("select archive_reason from brands where id = %s", (brand["id"],))
    assert reason.fetchone() == ("user",)
    # Gone from the switcher, and a deleted brand never returns on an upgrade.
    assert api.get("/api/account/brands", headers=headers).json()["brands"] == []


def test_deleting_frees_a_slot_and_its_questions(api: TestClient, db: Connection) -> None:
    user, headers = agency(db)
    path = _with_profile(api, headers)
    brand_id = path.rsplit("/", 1)[1]
    domain = api.get(path, headers=headers).json()["domain"]
    db.execute("insert into github_connections (brand_id, installation_id) values (%s, 1)",
               (brand_id,))  # fmt: skip
    assert api.post(f"{path}/delete", json={"domain": domain}, headers=headers).status_code == 204
    overview = api.get("/api/account/brands", headers=headers).json()
    assert overview["questions"]["used"] == 0 and overview["brand_slots"]["used"] == 0
    left = db.execute("select count(*) from github_connections where brand_id = %s", (brand_id,))
    assert left.fetchone() == (0,)
    assert live(db, user) == 0


def test_nobody_deletes_another_accounts_brand(api: TestClient, db: Connection) -> None:
    owner, headers = agency(db)
    url = site()
    brand = add(api, headers, url).json()
    _, other = agency(db)
    refused = api.post(f"/api/brands/{brand['id']}/delete", json={"domain": url}, headers=other)
    assert code(refused) == (404, "brand_not_found")
    assert live(db, owner) == 1


def test_replaces_never_touches_another_accounts_brand(api: TestClient, db: Connection) -> None:
    owner, headers = agency(db)
    theirs = add(api, headers).json()
    _, other = agency(db)
    add(api, other, replaces=theirs["id"])
    assert live(db, owner) == 1


def test_a_one_brand_plan_cannot_delete_its_brand(api: TestClient, db: Connection) -> None:
    """Deleting and adding again would start a new first measurement each time."""
    for plan in ("pro", "starter"):
        user, headers = agency(db, plan)
        url = site()
        brand = add(api, headers, url).json()
        refused = api.post(f"/api/brands/{brand['id']}/delete", json={"domain": url},
                           headers=headers)  # fmt: skip
        assert code(refused) == (402, "plan_required")
        assert refused.json()["detail"]["required_plan"] == "agency"
        assert live(db, user) == 1


def test_a_deleted_brand_stays_archived_after_a_downgrade_and_upgrade(db: Connection) -> None:
    from kyro_api.billing import plans
    from test_plan_limits import subscribe

    user = create_user(db)
    subscribe(db, user, "agency")
    kept = insert(db, "brands", user_id=user, domain=site(), status="active")
    deleted = insert(db, "brands", user_id=user, domain=site(), status="active")
    db.execute(
        "update brands set status = 'archived', archived_at = now(), archive_reason = 'user' "
        "where id = %s",
        (deleted,),
    )
    subscribe(db, user, "pro")
    plans.reconcile(db, user, keep_brand=kept)
    subscribe(db, user, "agency")
    plans.reconcile(db, user, keep_brand=kept)
    assert live(db, user) == 1


def test_deleting_stops_queued_work(api: TestClient, db: Connection) -> None:
    user, headers = agency(db)
    url = site()
    brand = add(api, headers, url).json()
    assert api.post(f"/api/brands/{brand['id']}/delete", json={"domain": url},
                    headers=headers).status_code == 204  # fmt: skip
    crawl = db.execute("select status, error_code from crawls where brand_id = %s",
                       (brand["id"],)).fetchone()  # fmt: skip
    assert crawl == ("failed", "brand_deleted")
    assert live(db, user) == 0


def test_first_measurements_are_counted_for_the_account(api: TestClient, db: Connection) -> None:
    """Agency: the month's first runs (plans table) bound how many new brands can be measured, so
    deleting a measured brand and adding another cannot start first measurements without end."""
    user, headers = agency(db)
    # A smaller allowance than the plan's, as the team can set for one account.
    insert(db, "entitlement_overrides", user_id=user, key="first_runs_month", value=Jsonb(3),
           reason="test", expires_at=datetime.now(UTC) + timedelta(days=1))  # fmt: skip
    first, second = _with_profile(api, headers), _with_profile(api, headers)
    assert api.put(f"{first}/prompts", json={"questions": _questions(3, "a")},
                   headers=headers).status_code == 200  # fmt: skip
    assert api.post(f"{first}/measure", headers=headers).status_code == 202
    assert api.post(f"{first}/measure", headers=headers).status_code == 202  # A retry counts once.
    assert api.put(f"{second}/prompts", json={"questions": _questions(1, "b")},
                   headers=headers).status_code == 200  # fmt: skip
    refused = api.post(f"{second}/measure", headers=headers)
    assert code(refused)[1] == "limit_reached"
    still = db.execute("select status from brands where id = %s", (second.rsplit("/", 1)[1],))
    assert still.fetchone() == ("setup",)
