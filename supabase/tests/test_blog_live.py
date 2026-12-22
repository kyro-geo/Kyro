"""Is the article published, and what was observed after it (FR-5.6, BR-27, BR-34, FT-86). The
site is stored pages and a fake fetcher; the engines' answers are stored runs. Nothing is
called."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from kyro_api.blog.live import detect, get_fetcher, is_published, verify
from kyro_api.crawler.network import FetchError, Page
from seed import insert
from test_blog_generation import (  # noqa: F401 - fixtures
    FACT,
    draft_of,
    forget_calls,
    generate,
    ready,
    settings,
    work,
    writer,
)
from test_brands_api import code

Connection = psycopg.Connection[Any]
BODY = (
    FACT + " The fee depends on scope.\n\n## What affects the fee\n\n"
    "The fee depends on your records.\n\n" + FACT
)


def test_is_published() -> None:
    page = "Annual returns. " + BODY.replace("## What affects the fee", "What affects it")
    assert is_published(page, BODY)
    assert not is_published("A different page about payroll.", BODY)
    summary_only = FACT + " The fee depends on scope."
    assert not is_published(summary_only, BODY + "\n\nOne more paragraph of new text here.\n\n"
                            "And another paragraph that is not on the page.")  # fmt: skip


def published(api: TestClient, db: Connection) -> tuple[str, dict[str, str], str, str, str]:
    """A generated article with the brand's questions as targets, copied by the owner."""
    path, headers, brand, task, _ = ready(api, db)
    prompts = [str(p) for (p,) in db.execute(
        "select id from prompts where brand_id = %s order by text limit 4", (brand,)
    )]  # fmt: skip
    job = generate(api, path, task, headers, prompt_ids=prompts).json()
    assert work(db, job["id"], writer()) == "succeeded"
    draft = draft_of(db, task)
    assert draft is not None
    api.post(f"{path}/blog/drafts/{draft['id']}/copy", headers=headers)
    return path, headers, brand, task, str(draft["id"])


def weekly(db: Connection, brand: str, week: date, mentioned: int) -> None:
    """One run per target question and engine (16 answers), `mentioned` of them naming us."""
    prompts = [p for (p,) in db.execute(
        "select unnest(prompt_ids) from article_drafts where brand_id = %s", (brand,)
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


def test_found_confirmed_and_verified(api: TestClient, db: Connection) -> None:
    """FT-86: the crawl finds the page; the owner confirms (Done); two weekly snapshots later
    the target questions are mentioned more often, so the system sets Verified."""
    path, headers, brand, task, draft = published(api, db)
    body = db.execute("select body from article_drafts where id = %s", (draft,)).fetchone()
    assert body is not None
    insert(db, "pages", brand_id=brand, url="https://shop.example/blog/fees", text=body[0])
    assert detect(db, brand) == 1
    url = f"{path}/blog/drafts/{draft}"
    confirmed = api.post(f"{url}/confirm-published", headers=headers).json()
    assert confirmed["task_status"] == "done"
    assert confirmed["live_url"] == "https://shop.example/blog/fees"
    found = api.get(f"{url}/measure", headers=headers).json()
    assert found["state"] == "waiting" and found["weeks_after"] == 0
    assert verify(db, brand) == 0  # One snapshot or none: it stays Done.
    for weeks_ago in (5, 4, 3):
        weekly(db, brand, monday(7 * weeks_ago), mentioned=1)
    db.execute("update article_drafts set detected_at = %s where id = %s",
               (datetime.now(UTC) - timedelta(days=21), draft))  # fmt: skip
    for weeks_ago in (2, 1):
        weekly(db, brand, monday(7 * weeks_ago), mentioned=14)
    found = api.get(f"{url}/measure", headers=headers).json()
    assert found["state"] == "higher_after", found
    assert "observed after you published" in found["note"].casefold()
    assert "caused" not in found["note"].casefold()
    assert verify(db, brand) == 1
    status = db.execute("select status from tasks where id = %s", (task,)).fetchone()
    actor = db.execute("select actor from task_events where task_id = %s "
                       "and to_status = 'verified'", (task,)).fetchone()  # fmt: skip
    assert status == ("verified",) and actor == ("system",)


def test_overlapping_bands_stay_done(api: TestClient, db: Connection) -> None:
    path, headers, brand, task, draft = published(api, db)
    db.execute("update article_drafts set detected_at = %s where id = %s",
               (datetime.now(UTC) - timedelta(days=21), draft))  # fmt: skip
    api.post(f"{path}/blog/drafts/{draft}/confirm-published", headers=headers)
    for weeks_ago, mentioned in ((5, 5), (4, 6), (2, 6), (1, 5)):
        weekly(db, brand, monday(7 * weeks_ago), mentioned=mentioned)
    found = api.get(f"{path}/blog/drafts/{draft}/measure", headers=headers).json()
    assert found["state"] == "no_visible_change"
    assert verify(db, brand) == 0
    assert db.execute("select status from tasks where id = %s", (task,)).fetchone() == ("done",)


class FakeFetcher:
    def __init__(self, pages: dict[str, bytes | Exception]) -> None:
        self.pages = pages

    def get(self, url: str, **_: Any) -> Page:
        found = self.pages.get(url)
        if isinstance(found, Exception):
            raise found
        if found is None:
            return Page(url, 404, {}, b"")
        return Page(url, 200, {"content-type": "text/html"}, found)


def test_a_pasted_address_must_be_ours_reachable_and_hold_it(
    api: TestClient, db: Connection
) -> None:
    """FR-5.6: the fallback. An address off the site, unreachable, or without the article is
    refused; the right one is linked to the draft."""
    path, headers, brand, _, draft = published(api, db)
    domain = db.execute("select domain from brands where id = %s", (brand,)).fetchone()
    assert domain is not None
    body = db.execute("select body from article_drafts where id = %s", (draft,)).fetchone()
    assert body is not None
    paragraphs = "".join(f"<p>{line}</p>" for line in body[0].split("\n\n"))
    good = f"https://{domain[0]}/blog/fees"
    fake = FakeFetcher({
        good: f"<html><body><article>{paragraphs}</article></body></html>".encode(),
        f"https://{domain[0]}/other": b"<html><body><p>Payroll services.</p></body></html>",
        f"https://{domain[0]}/down": FetchError("unreachable"),
    })  # fmt: skip
    api.app.dependency_overrides[get_fetcher] = lambda: fake  # type: ignore[attr-defined]
    url = f"{path}/blog/drafts/{draft}/live-url"
    assert code(api.post(url, json={"url": "https://elsewhere.example/blog/fees"},
                         headers=headers)) == (422, "not_your_site")  # fmt: skip
    assert code(api.post(url, json={"url": f"https://{domain[0]}/down"}, headers=headers)) == (
        422, "url_unreachable",
    )  # fmt: skip
    assert code(api.post(url, json={"url": f"https://{domain[0]}/gone"}, headers=headers)) == (
        422, "url_unreachable",
    )  # fmt: skip
    assert code(api.post(url, json={"url": f"https://{domain[0]}/other"}, headers=headers)) == (
        409, "article_not_on_page",
    )  # fmt: skip
    linked = api.post(url, json={"url": good}, headers=headers)
    assert linked.status_code == 200, linked.text
    assert linked.json()["live_url"] == good and linked.json()["detected_at"]


def test_confirm_needs_the_page(api: TestClient, db: Connection) -> None:
    path, headers, _, _, draft = published(api, db)
    found = api.post(f"{path}/blog/drafts/{draft}/confirm-published", headers=headers)
    assert code(found) == (409, "not_live_yet")
