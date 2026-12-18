"""Share of Voice from stored answers to the screen's numbers (FR-3.2, API-51, FT-102, FT-59,
D-055). Answers are made up; every number in the response must trace back to them."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import jwt
import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from kyro_api.measure.sov import recent_weeks, snapshot_week, unsnapshotted
from seed import insert
from test_brands_api import code, login, prepare
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
N = 50
TODAY = datetime.now(UTC).date()
MONDAY = TODAY - timedelta(days=TODAY.weekday())
LAST = MONDAY - timedelta(weeks=1)  # The latest week that has ended.
WEEKS = [LAST - timedelta(weeks=7 - i) for i in range(8)]
# FR-3.2's fixture, in answers of 50 a week.
YOU = [8, 9, 8, 10, 10, 11, 11, 12]
RIVALS = {
    ("Lahore Tax Advisors", "lta.example"): [15, 14, 15, 14, 14, 14, 14, 14],
    ("Al-Rehman Financial", "alrehman.example"): [10, 10, 9, 10, 9, 10, 9, 9],
    ("Tariq & Associates", "tariq.example"): [6, 5, 6, 5, 6, 5, 5, 5],
}


def brand_with_rivals(api: TestClient, db: Connection, queue: Jobs) -> tuple[str, dict[str, str]]:
    headers = login(db)
    on_starter(db, headers)
    user = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})
    db.execute("update subscriptions set plan_id = 'pro' where user_id = %s", (user["sub"],))
    path = prepare(api, headers)
    for name, domain in RIVALS:
        added = api.post(f"{path}/competitors", json={"name": name, "url": domain}, headers=headers)
        assert added.status_code == 201, added.text
    return path, headers


def questions(db: Connection, brand: str, count: int, *, branded: bool = False) -> list[UUID]:
    return [
        insert(
            db, "prompts", brand_id=brand, text=f"q{i} {branded}",
            normalized_text=f"q{i} {branded}", is_branded=branded, source="user",
            status="active", activated_at="2026-11-01",
        )
        for i in range(count)
    ]  # fmt: skip


def answer(
    db: Connection,
    brand: str,
    prompt: UUID,
    engine: str,
    week: date,
    text: str,
    own: bool,
    **more: Any,
) -> UUID:
    db.execute("update engines set enabled = true where id = %s", (engine,))
    values = {
        "status": "succeeded", "model_id": f"{engine}-model", "answer_text": text,
        "raw": psycopg.types.json.Jsonb({"names_text": text}), "answered_at": "2026-12-01",
        "parsed_at": "2026-12-01", "parser_version": "v1",
    } | more  # fmt: skip
    if values["status"] != "succeeded":
        values = {"status": values["status"]}
    run = insert(
        db, "probe_runs", brand_id=brand, prompt_id=prompt, engine=engine, week=week, **values
    )
    if own:
        insert(db, "mentions", brand_id=brand, run_id=run, name="Example Dental", is_own=True,
               rank=1, sentiment="neutral")  # fmt: skip
    return run


def fixture_weeks(db: Connection, brand: str, engine: str = "chatgpt") -> list[UUID]:
    prompts = questions(db, brand, N)
    for w, week in enumerate(WEEKS):
        for i, prompt in enumerate(prompts):
            named = [name for (name, _), ks in RIVALS.items() if i < ks[w]]
            own = i >= N - YOU[w]  # The owner is named in other answers than the rivals.
            text = " and ".join(named + (["Example Dental"] if own else [])) or "No firm"
            answer(db, brand, prompt, engine, week, text, own)
        assert snapshot_week(db, UUID(brand), week) > 0
    return prompts


def test_the_srs_fixture_end_to_end(api: TestClient, db: Connection, queue: Jobs) -> None:
    """FT-102: share, change, rank, leader, brackets and table match the stored answers."""
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    fixture_weeks(db, brand)
    sov = api.get(f"{path}/sov", headers=headers).json()
    assert sov["weeks"] == [week.isoformat() for week in WEEKS]
    you = next(b for b in sov["businesses"] if b["is_own"])
    assert (you["current"]["share"], you["change_points"], you["change"]) == (
        0.24,
        8,
        "within_noise",
    )
    assert (you["rank"], len(sov["businesses"]), you["rank_within_noise"]) == (2, 4, True)
    assert (sov["leader"]["name"], sov["leader"]["current"]["share"]) == (
        "Lahore Tax Advisors",
        0.28,
    )
    assert sov["leader_within_noise"] is True
    assert [p["k"] for p in you["series"]] == YOU
    assert {p["n"] for p in you["series"]} == {N}
    assert round(you["current"]["low"], 3) == 0.143 and round(you["current"]["high"], 3) == 0.374
    assert sov["data_as_of"] is not None
    # The same answers, all engines together: only ChatGPT answered, so the numbers are the same.
    assert sov["engine"] == "all" and sov["engines"] == [
        "all",
        "chatgpt",
        "gemini",
        "perplexity",
        "claude",
    ]
    chatgpt = api.get(f"{path}/sov?engine=chatgpt", headers=headers).json()
    assert [b["current"] for b in chatgpt["businesses"]] == [
        b["current"] for b in sov["businesses"]
    ]
    gemini = api.get(f"{path}/sov?engine=gemini", headers=headers).json()
    assert (gemini["weeks"], gemini["leader"]) == ([], None)


def test_engines_and_plans(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    path = prepare(api, headers)
    assert code(api.get(f"{path}/sov", headers=headers)) == (402, "plan_required")
    assert code(api.get(f"{path}/where-they-win", headers=headers)) == (402, "plan_required")
    on_starter(db, headers)
    sov = api.get(f"{path}/sov", headers=headers).json()
    assert sov["engines"] == ["all", "chatgpt", "gemini", "perplexity"]
    assert (sov["weeks"], sov["businesses"][0]["current"], sov["data_as_of"]) == ([], None, None)
    claude = api.get(f"{path}/sov?engine=claude", headers=headers)
    assert (
        code(claude) == (402, "plan_required") and claude.json()["detail"]["required_plan"] == "pro"
    )
    assert code(api.get(f"{path}/sov?engine=bing", headers=headers)) == (404, "engine_not_found")


def test_a_week_is_counted_only_when_every_answer_is_in(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, _ = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    first, second = questions(db, brand, 2)
    branded = questions(db, brand, 1, branded=True)[0]
    answer(db, brand, first, "chatgpt", LAST, "Lahore Tax Advisors", own=False)
    answer(db, brand, branded, "chatgpt", LAST, "Example Dental", own=True)
    waiting = answer(db, brand, second, "gemini", LAST, "", own=False, status="queued")
    # Gemini still waits, so nothing of the week is stored.
    assert snapshot_week(db, UUID(brand), LAST) == 0
    db.execute(
        "update probe_runs set status = 'failed', error_code = 'x' where id = %s", (waiting,)
    )
    snapshot_week(db, UUID(brand), LAST)
    stored = db.execute(
        "select engine, competitor_id is null, k, n, questions from sov_snapshots "
        "where brand_id = %s order by engine nulls first, 2 desc, k",
        (brand,),
    ).fetchall()
    # A failed answer is left out, not counted as "not named". Gemini had no answer, so there is
    # no "all engines" row for the week (D-055). The branded question is left out (D-009).
    assert {row[0] for row in stored} == {"chatgpt"}
    assert ("chatgpt", True, 0, 1, 1) in stored and ("chatgpt", False, 1, 1, 1) in stored


def test_where_they_win_lists_only_lost_questions(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-59: only questions where a competitor appears and the brand does not."""
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    lost, shared, nobody = questions(db, brand, 3)
    answer(db, brand, lost, "chatgpt", LAST, "Ask Lahore Tax Advisors or tariq.example", own=False)
    answer(db, brand, shared, "chatgpt", LAST, "Lahore Tax Advisors and Example Dental", own=True)
    answer(db, brand, nobody, "chatgpt", LAST, "Some other firm", own=False)
    snapshot_week(db, UUID(brand), LAST)
    wins = api.get(f"{path}/where-they-win", headers=headers).json()
    assert wins["week"] == LAST.isoformat()
    assert [(w["prompt_id"], w["competitors"], w["engines"]) for w in wins["wins"]] == [
        (str(lost), ["Lahore Tax Advisors", "Tariq & Associates"], ["chatgpt"])
    ]


def test_a_new_competitor_is_counted_in_past_answers(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompt = questions(db, brand, 1)[0]
    answer(db, brand, prompt, "chatgpt", WEEKS[0], "Smile Clinic", own=False)
    answer(db, brand, prompt, "chatgpt", LAST, "Smile Clinic", own=False)
    for week in (WEEKS[0], LAST):
        snapshot_week(db, UUID(brand), week)
    removed = api.get(f"{path}/competitors", headers=headers).json()["competitors"][0]["id"]
    assert api.delete(f"{path}/competitors/{removed}", headers=headers).status_code == 204
    queue.sent.clear()
    api.post(
        f"{path}/competitors",
        json={"name": "Smile Clinic", "url": "smile.example"},
        headers=headers,
    )
    assert ("kyro.share_of_voice", brand) in queue.sent
    for week in (WEEKS[0], LAST):  # What the job does.
        snapshot_week(db, UUID(brand), week)
    sov = api.get(f"{path}/sov", headers=headers).json()
    smile = next(b for b in sov["businesses"] if b["name"] == "Smile Clinic")
    assert [p and p["k"] for p in smile["series"]] == [1, 1]
    # A removed competitor is not shown, though its rows (ChatGPT and all engines, two weeks)
    # are kept for when it comes back.
    assert removed not in {b["competitor_id"] for b in sov["businesses"]}
    assert db.execute(
        "select count(*) from sov_snapshots where competitor_id = %s", (removed,)
    ).fetchone() == (4,)


def test_model_changes_are_marked(api: TestClient, db: Connection, queue: Jobs) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompt = questions(db, brand, 1)[0]
    for week in (WEEKS[0], LAST):
        answer(db, brand, prompt, "gemini", week, "Example Dental", own=True)
        snapshot_week(db, UUID(brand), week)
    model = f"gemini-test-{uuid4()}"
    insert(
        db, "model_markers", engine="gemini", changed_on=WEEKS[3], from_model="a", to_model=model
    )
    try:
        sov = api.get(f"{path}/sov?engine=gemini", headers=headers).json()
        assert [(m["engine"], m["to_model"]) for m in sov["markers"]] == [("gemini", model)]
        chatgpt = api.get(f"{path}/sov?engine=chatgpt", headers=headers).json()
        assert model not in {m["to_model"] for m in chatgpt["markers"]}
    finally:
        db.execute("delete from model_markers where to_model = %s", (model,))


def test_a_week_in_progress_is_not_counted(api: TestClient, db: Connection, queue: Jobs) -> None:
    """Questions are asked on their own weekday, so this week holds only some of them."""
    path, _ = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompt = questions(db, brand, 1)[0]
    answer(db, brand, prompt, "chatgpt", MONDAY, "Lahore Tax Advisors", own=False)
    assert snapshot_week(db, UUID(brand), MONDAY) == 0
    # A week later it has ended, and is counted.
    later = datetime.now(UTC) + timedelta(weeks=1)
    assert snapshot_week(db, UUID(brand), MONDAY, now=later) > 0
    assert recent_weeks(db, UUID(brand), later) == [MONDAY]
    assert recent_weeks(db, UUID(brand)) == []


def test_reruns_spot_checks_and_unread_answers(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    first, second = questions(db, brand, 2)
    answer(db, brand, first, "chatgpt", LAST, "Example Dental", own=True)
    answer(db, brand, second, "chatgpt", LAST, "Lahore Tax Advisors", own=False, parsed_at=None,
           parser_version=None, answered_at=datetime.now(UTC))  # fmt: skip
    assert snapshot_week(db, UUID(brand), LAST) == 0  # An answer not read yet holds the week.
    db.execute(
        "update probe_runs set parsed_at = now(), parser_version = 'v1' where prompt_id = %s",
        (second,),
    )
    # A re-run and a spot-check repeat a question already counted: never counted (D-044).
    answer(db, brand, first, "chatgpt", LAST, "Lahore Tax Advisors", own=False, run_no=2)
    check = insert(db, "spot_checks", brand_id=brand, prompt_ids=[first], engines=["chatgpt"],
                   idempotency_key="spot-check-1")  # fmt: skip
    answer(db, brand, first, "chatgpt", LAST, "Lahore Tax Advisors", own=False,
           spot_check_id=check)  # fmt: skip
    snapshot_week(db, UUID(brand), LAST)
    sov = api.get(f"{path}/sov", headers=headers).json()
    you = next(b for b in sov["businesses"] if b["is_own"])
    lta = next(b for b in sov["businesses"] if b["name"] == "Lahore Tax Advisors")
    assert (you["current"]["k"], lta["current"]["k"], you["current"]["n"]) == (1, 1, 2)


def test_engines_pool_by_question_and_a_changed_engine_set_is_not_compared(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompts = questions(db, brand, 4)
    # Three weeks on ChatGPT and Gemini; in the last one every Gemini answer failed.
    for week in WEEKS[-3:]:
        for prompt in prompts:
            answer(db, brand, prompt, "chatgpt", week, "No firm", own=False)
            if week == LAST:
                answer(db, brand, prompt, "gemini", week, "", own=False, status="failed")
            else:
                answer(db, brand, prompt, "gemini", week, "Example Dental", own=True)
        snapshot_week(db, UUID(brand), week)
    stored = db.execute(
        "select week, n, questions, engines from sov_snapshots where brand_id = %s "
        "and engine is null and competitor_id is null order by week",
        (brand,),
    ).fetchall()
    # Two answers of one question count as one question in the band.
    assert [(n, q, e) for _, n, q, e in stored] == [(8, 4, ["chatgpt", "gemini"])] * 2
    sov = api.get(f"{path}/sov", headers=headers).json()
    # The outage week has no "all engines" row: the window skips it, with no false drop.
    assert sov["weeks"] == [w.isoformat() for w in WEEKS[-3:-1]]
    you = next(b for b in sov["businesses"] if b["is_own"])
    assert (you["current"]["share"], you["change"]) == (0.5, "within_noise")
    chatgpt = api.get(f"{path}/sov?engine=chatgpt", headers=headers).json()
    assert len(chatgpt["weeks"]) == 3 and chatgpt["counted"] == ["chatgpt"]
    # An older week that counted other engines is left out, and the screen says so.
    db.execute("update engines set enabled = true where id = 'perplexity'")
    week = WEEKS[0]
    for prompt in prompts:
        answer(db, brand, prompt, "perplexity", week, "Example Dental", own=True)
    snapshot_week(db, UUID(brand), week)
    later = api.get(f"{path}/sov", headers=headers).json()
    assert later["weeks"] == sov["weeks"] and later["earlier_left_out"] is True


def test_a_name_inside_the_owners_name_is_refused(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    db.execute("delete from competitors where brand_id = %s", (path.rsplit("/", 1)[1],))
    response = api.post(f"{path}/competitors", json={"name": "Dental", "url": "dental.example"},
                        headers=headers)  # fmt: skip
    assert code(response) == (400, "name_overlaps_yours")


def test_an_engine_down_for_most_of_a_week_does_not_move_all_engines(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """Review round 2: Gemini always names the owner and ChatGPT never does. In the last week
    Gemini fails on 3 of 4 questions; pooling what is left would read as a fall."""
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompts = questions(db, brand, 4)
    for week in WEEKS[-2:]:
        for i, prompt in enumerate(prompts):
            answer(db, brand, prompt, "chatgpt", week, "No firm", own=False)
            if week == LAST and i > 0:
                answer(db, brand, prompt, "gemini", week, "", own=False, status="failed")
            else:
                answer(db, brand, prompt, "gemini", week, "Example Dental", own=True)
        snapshot_week(db, UUID(brand), week)
    sov = api.get(f"{path}/sov", headers=headers).json()
    you = next(b for b in sov["businesses"] if b["is_own"])
    # Only the question both engines answered counts in the last week: still half.
    assert you["current"]["share"] == 0.5 and (you["current"]["k"], you["current"]["n"]) == (1, 2)
    assert you["change"] == "within_noise" and sov["questions_left_out"] == 3


def test_a_run_lost_in_an_ended_week_does_not_hold_it_forever(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, _ = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    first, second, third = questions(db, brand, 3)
    answer(db, brand, first, "chatgpt", LAST, "Example Dental", own=True)
    lost = answer(db, brand, second, "chatgpt", LAST, "", own=False, status="running")
    assert snapshot_week(db, UUID(brand), LAST) == 0
    db.execute("update probe_runs set queued_at = now() - interval '1 day' where id = %s", (lost,))
    assert snapshot_week(db, UUID(brand), LAST) > 0
    # An answer never read is left out too once it is past the limit, never counted as "not named".
    unread = answer(db, brand, third, "chatgpt", LAST, "No firm", own=False, parsed_at=None,
                    parser_version=None, answered_at=datetime.now(UTC))  # fmt: skip
    assert snapshot_week(db, UUID(brand), LAST) == 0
    db.execute("update probe_runs set answered_at = now() - interval '1 day' where id = %s",
               (unread,))  # fmt: skip
    assert snapshot_week(db, UUID(brand), LAST) > 0
    n = db.execute(
        "select n from sov_snapshots where brand_id = %s and engine = 'chatgpt' "
        "and competitor_id is null",
        (brand,),
    ).fetchone()
    assert n == (1,)


def test_the_daily_catch_up_counts_a_week_nothing_else_counted(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, _ = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompt = questions(db, brand, 1)[0]
    answer(db, brand, prompt, "chatgpt", LAST, "Lahore Tax Advisors", own=False)
    assert (UUID(brand), LAST) in unsnapshotted(db)
    for found, week in unsnapshotted(db):
        snapshot_week(db, found, week)
    assert (UUID(brand), LAST) not in unsnapshotted(db)


def test_adding_again_with_new_aliases_renames_and_recounts(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    name, domain = next(iter(RIVALS))
    queue.sent.clear()
    again = api.post(f"{path}/competitors", json={"name": name, "url": domain, "aliases": ["LTA"]},
                     headers=headers)  # fmt: skip
    assert again.status_code == 201, again.text
    assert again.json()["aliases"] == ["LTA"]
    assert [job for job, _ in queue.sent] == ["kyro.share_of_voice"]
    queue.sent.clear()
    api.post(f"{path}/competitors", json={"name": name, "url": domain, "aliases": ["LTA"]},
             headers=headers)  # fmt: skip
    assert queue.sent == []  # Nothing changed, nothing to count.
    api.post(f"{path}/competitors", json={"name": name, "url": domain}, headers=headers)
    assert queue.sent == []  # Aliases left out are kept.
    kept = db.execute("select aliases from competitors where domain = %s", (domain,)).fetchall()
    assert kept == [(["LTA"],)]


def test_weeks_counting_an_engine_the_plan_no_longer_has_are_not_shown(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = brand_with_rivals(api, db, queue)
    brand = path.rsplit("/", 1)[1]
    prompt = questions(db, brand, 1)[0]
    for engine in ("chatgpt", "claude"):
        answer(db, brand, prompt, engine, LAST, "Lahore Tax Advisors", own=False)
    snapshot_week(db, UUID(brand), LAST)
    user = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})
    db.execute("update subscriptions set plan_id = 'starter' where user_id = %s", (user["sub"],))
    sov = api.get(f"{path}/sov", headers=headers).json()
    assert sov["weeks"] == [] and sov["earlier_left_out"] is True
    wins = api.get(f"{path}/where-they-win", headers=headers).json()
    assert wins["wins"] == []
