"""Is the article published, and what was observed after it (FR-5.6, BR-27, BR-34, FT-86). The
site is stored pages and a fake fetcher; the engines' answers are stored runs. Nothing is
called."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from kyro_api.blog.live import detect, get_fetcher, is_published, to_verify, verify
from kyro_api.crawler.extract import extract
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
    """Pages by address; `redirects` sends one address to another, through `allow` as the real
    fetcher does on every hop."""

    def __init__(
        self, pages: dict[str, bytes | Exception], redirects: dict[str, str] | None = None
    ) -> None:
        self.pages = pages
        self.redirects = redirects or {}

    def get(self, url: str, allow: Any = None, **_: Any) -> Page:
        if url in self.redirects:
            url = self.redirects[url]
            if allow is not None and not allow(url):
                raise FetchError("redirect_refused")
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


LISTS = """Kyro Accountants files annual returns for small shops in Lahore every year.

## What you need

- Your bank statements for the whole tax year
- Receipts for every business expense you claim
1. Send them to us before the end of August

| Item | Fee |
|---|---|
| Return | Rs 5,000 |

![A desk with papers](https://shop.example/desk.png)

We check every figure before the return is filed with the tax office."""


def test_lists_and_tables_published_as_html_are_found() -> None:
    html = (
        "<html><body><article><h1>Annual returns</h1><p>Kyro Accountants files annual returns "
        "for small shops in Lahore every year.</p><h2>What you need</h2><ul><li>Your bank "
        "statements for the whole tax year</li><li>Receipts for every business expense you "
        "claim</li></ul><ol><li>Send them to us before the end of August</li></ol><table><tr>"
        "<th>Item</th><th>Fee</th></tr><tr><td>Return</td><td>Rs 5,000</td></tr></table>"
        "<img alt='A desk with papers' src='/desk.png'><p>We check every figure before the "
        "return is filed with the tax office.</p></article></body></html>"
    )
    text = extract("https://shop.example/blog/returns", html.encode(), "text/html").text
    assert is_published(text, LISTS)


def test_the_summary_alone_is_not_the_article() -> None:
    """A listing page holds the summary as an excerpt; one short paragraph is never enough."""
    excerpt = "Latest posts. " + LISTS.split("\n")[0] + " Read more."
    assert not is_published(excerpt, LISTS)
    assert not is_published(FACT, FACT)


def test_the_articles_own_page_wins_and_others_brands_pages_do_not_count(
    api: TestClient, db: Connection
) -> None:
    _, _, brand, _, draft = published(api, db)
    body = db.execute("select body from article_drafts where id = %s", (draft,)).fetchone()
    assert body is not None
    rival = db.execute(
        "select id from competitors where brand_id = %s limit 1", (brand,)
    ).fetchone()
    assert rival is not None, "the fixture brand tracks a competitor"
    rival = rival[0]
    insert(db, "pages", brand_id=brand, competitor_id=rival, url="https://rival.example/copy",
           text=body[0])  # fmt: skip
    insert(db, "pages", brand_id=brand, url="https://shop.example/old", text=body[0],
           gone_at=datetime.now(UTC))  # fmt: skip
    assert detect(db, brand) == 0
    index = "Blog. " + body[0] + " " + " ".join(["Another post about payroll."] * 60)
    insert(db, "pages", brand_id=brand, url="https://shop.example/blog", text=index)
    insert(db, "pages", brand_id=brand, url="https://shop.example/blog/fees", text=body[0])
    assert detect(db, brand) == 1
    found = db.execute("select live_url from article_drafts where id = %s", (draft,)).fetchone()
    assert found == ("https://shop.example/blog/fees",)
    assert detect(db, brand) == 0  # Once found, it is not looked for again.


def test_no_targets_and_lower_after_never_verify(api: TestClient, db: Connection) -> None:
    path, headers, brand, task, draft = published(api, db)
    db.execute("update article_drafts set detected_at = %s where id = %s",
               (datetime.now(UTC) - timedelta(days=21), draft))  # fmt: skip
    api.post(f"{path}/blog/drafts/{draft}/confirm-published", headers=headers)
    assert [str(b) for b in to_verify(db)] == [brand]
    for weeks_ago, mentioned in ((5, 14), (4, 15), (2, 1), (1, 0)):
        weekly(db, brand, monday(7 * weeks_ago), mentioned=mentioned)
    found = api.get(f"{path}/blog/drafts/{draft}/measure", headers=headers).json()
    assert found["state"] == "lower_after"
    assert verify(db, brand) == 0
    db.execute("update article_drafts set prompt_ids = '{}' where id = %s", (draft,))
    found = api.get(f"{path}/blog/drafts/{draft}/measure", headers=headers).json()
    assert found["state"] == "waiting" and "no target questions" in found["note"]
    assert db.execute("select status from tasks where id = %s", (task,)).fetchone() == ("done",)


def test_an_engine_added_after_publishing_does_not_count(api: TestClient, db: Connection) -> None:
    """A plan upgrade adds Claude after the article: its answers are left out on both sides."""
    path, headers, brand, _, draft = published(api, db)
    db.execute("update article_drafts set detected_at = %s where id = %s",
               (datetime.now(UTC) - timedelta(days=21), draft))  # fmt: skip
    for weeks_ago, mentioned in ((5, 1), (4, 1), (2, 1), (1, 1)):
        weekly(db, brand, monday(7 * weeks_ago), mentioned=mentioned)
    db.execute("delete from probe_runs where brand_id = %s and engine = 'claude' and week < %s",
               (brand, monday(21)))  # fmt: skip
    found = api.get(f"{path}/blog/drafts/{draft}/measure", headers=headers).json()
    assert found["after"]["answers"] == found["before"]["answers"]
    # A downgrade drops an engine after publishing: it leaves both sides too.
    db.execute("delete from probe_runs where brand_id = %s and engine = 'gemini' and week > %s",
               (brand, monday(21)))  # fmt: skip
    found = api.get(f"{path}/blog/drafts/{draft}/measure", headers=headers).json()
    assert found["after"]["answers"] == found["before"]["answers"]


def test_redirects_off_site_and_robots_are_refused(api: TestClient, db: Connection) -> None:
    path, headers, brand, _, draft = published(api, db)
    domain = db.execute("select domain from brands where id = %s", (brand,)).fetchone()
    assert domain is not None
    site = f"https://{domain[0]}"
    fake = FakeFetcher(
        {f"{site}/robots.txt": b"User-agent: *\nDisallow: /private\n",
         "https://elsewhere.example/fees": b"<p>x</p>"},
        redirects={f"{site}/moved": "https://elsewhere.example/fees",
                   f"{site}/hop": f"{site}/private/fees"},
    )  # fmt: skip
    api.app.dependency_overrides[get_fetcher] = lambda: fake  # type: ignore[attr-defined]
    url = f"{path}/blog/drafts/{draft}/live-url"

    def post(address: str) -> tuple[int, str]:
        return code(api.post(url, json={"url": address}, headers=headers))

    assert post(f"{site}/private/fees") == (422, "robots_blocked")
    assert post(f"{site}/moved") == (422, "url_unreachable")
    assert post(f"{site}/hop") == (422, "url_unreachable")
    assert post(f"https://user@{domain[0]}/fees") == (422, "not_your_site")
    assert post(f"https://{domain[0]}:8443/fees") == (422, "not_your_site")
    assert post(f"https://blog.{domain[0]}/fees") == (422, "not_your_site")
    assert post(f"https://{domain[0]}.evil.example/fees") == (422, "not_your_site")
    fake.pages[f"{site}/robots.txt"] = FetchError("unreachable")
    fake.pages[f"{site}/fees"] = b"<p>x</p>"
    assert post(f"{site}/fees") == (422, "robots_unreadable")  # Unreadable robots.txt: no.
