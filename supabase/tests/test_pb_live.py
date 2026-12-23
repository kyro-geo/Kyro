"""Page Builder verification by slug pattern (FR-6.8, BR-34, BR-45). The site is stored pages
and the engines' answers are stored runs; nothing is called."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.page_builder.live import detect, to_verify, verify
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import insert
from test_brands_api import code
from test_pb_generation import forget_calls  # noqa: F401  Autouse: drops the recorded calls.
from test_pb_output import download, written

Connection = psycopg.Connection[Any]


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("not-a-real-key")})


def downloaded(api: TestClient, db: Connection, settings: Settings
               ) -> tuple[str, dict[str, str], str, str, str, str]:  # fmt: skip
    """Brand path, headers, brand, template, task and domain of a downloaded batch."""
    path, headers, batch = written(api, db, settings)
    assert download(api, path, batch, headers).status_code == 200
    row = db.execute(
        "select b.brand_id, b.template_id, p.task_id, r.domain from pb_batches b "
        "join pb_templates p on p.id = b.template_id join brands r on r.id = b.brand_id "
        "where b.id = %s",
        (batch,),
    ).fetchone()
    assert row is not None
    brand, template, task, domain = (str(v) for v in row)
    return path, headers, brand, template, task, domain


def weekly(db: Connection, brand: str, template: str, week: date, mentioned: int) -> None:
    """One run per pattern prompt and engine, `mentioned` of them naming us."""
    prompts = [p for (p,) in db.execute(
        "select unnest(prompt_ids) from pb_templates where id = %s", (template,)
    )]  # fmt: skip
    n = 0
    for prompt in prompts:
        for engine in ("chatgpt", "gemini", "perplexity", "claude"):
            run = insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine=engine,
                         week=week, run_no=1, status="succeeded", model_id="example-1",
                         answered_at=datetime.now(UTC), parsed_at=datetime.now(UTC),
                         parser_version="t", answer_text="An answer.")  # fmt: skip
            if n < mentioned:
                insert(db, "mentions", brand_id=brand, run_id=run, name="Shop", is_own=True,
                       rank=1)  # fmt: skip
            n += 1


def monday(days_ago: int) -> date:
    day = datetime.now(UTC).date() - timedelta(days=days_ago)
    return day - timedelta(days=day.weekday())


def test_found_by_slug_confirmed_and_verified(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, brand, template, task, domain = downloaded(api, db, settings)
    url = f"{path}/page-builder/templates/{template}"
    assert code(api.post(f"{url}/confirm-applied", headers=headers)) == (409, "not_live_yet")
    assert api.get(f"{url}/measure", headers=headers).json()["state"] == "not_live"
    # Pages that do not fit the pattern, or fit it but are not ours, are not counted.
    insert(db, "pages", brand_id=brand, url=f"https://{domain}/about/", text="About us.")
    insert(db, "pages", brand_id=brand, url=f"https://{domain}/plumber-in-quetta/", text="Old.")
    assert detect(db, brand) == 0
    insert(db, "pages", brand_id=brand, url=f"https://{domain}/services/plumber-in-lahore/",
           text="Plumber in Lahore.")  # fmt: skip
    insert(db, "pages", brand_id=brand, url=f"https://{domain}/plumber-in-karachi",
           text="Plumber in Karachi.")  # fmt: skip
    assert detect(db, brand) == 2
    assert detect(db, brand) == 0  # Safe after every crawl.
    found = db.execute("select detected_pages, detected_at is not null from pb_templates "
                       "where id = %s", (template,)).fetchone()  # fmt: skip
    assert found == (2, True)
    assert brand not in [str(b) for b in to_verify(db)]  # Not confirmed yet.
    confirmed = api.post(f"{url}/confirm-applied", headers=headers).json()
    assert confirmed["status"] == "done"
    measure = api.get(f"{url}/measure", headers=headers).json()
    assert measure["state"] == "waiting" and measure["live_pages"] == 2
    assert verify(db, brand) == 0
    for weeks_ago in (5, 4, 3):
        weekly(db, brand, template, monday(7 * weeks_ago), mentioned=1)
    db.execute("update pb_templates set detected_at = %s where id = %s",
               (datetime.now(UTC) - timedelta(days=21), template))  # fmt: skip
    for weeks_ago in (2, 1):
        weekly(db, brand, template, monday(7 * weeks_ago), mentioned=14)
    measure = api.get(f"{url}/measure", headers=headers).json()
    assert measure["state"] == "higher_after", measure
    assert "observed after you published" in measure["note"].casefold()
    assert "caused" not in measure["note"].casefold()
    assert verify(db, brand) == 1
    status = db.execute("select status from tasks where id = %s", (task,)).fetchone()
    actor = db.execute("select actor from task_events where task_id = %s "
                       "and to_status = 'verified'", (task,)).fetchone()  # fmt: skip
    assert status == ("verified",) and actor == ("system",)


def test_overlapping_bands_stay_done(api: TestClient, db: Connection, settings: Settings) -> None:
    path, headers, brand, template, task, domain = downloaded(api, db, settings)
    insert(db, "pages", brand_id=brand, url=f"https://{domain}/plumber-in-multan/", text="M.")
    assert detect(db, brand) == 1
    api.post(f"{path}/page-builder/templates/{template}/confirm-applied", headers=headers)
    for weeks_ago in (5, 4, 3):
        weekly(db, brand, template, monday(7 * weeks_ago), mentioned=6)
    db.execute("update pb_templates set detected_at = %s where id = %s",
               (datetime.now(UTC) - timedelta(days=21), template))  # fmt: skip
    for weeks_ago in (2, 1):
        weekly(db, brand, template, monday(7 * weeks_ago), mentioned=7)
    measure = api.get(f"{path}/page-builder/templates/{template}/measure",
                      headers=headers).json()  # fmt: skip
    assert measure["state"] == "no_visible_change"
    assert verify(db, brand) == 0
    assert db.execute("select status from tasks where id = %s", (task,)).fetchone() == ("done",)


def test_pages_not_downloaded_are_not_looked_for(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    _path, _headers, batch = written(api, db, settings)
    brand, domain = (str(v) for v in db.execute(
        "select b.brand_id, r.domain from pb_batches b join brands r on r.id = b.brand_id "
        "where b.id = %s", (batch,)).fetchone() or ())  # fmt: skip
    insert(db, "pages", brand_id=brand, url=f"https://{domain}/plumber-in-lahore/", text="L.")
    assert detect(db, brand) == 0
