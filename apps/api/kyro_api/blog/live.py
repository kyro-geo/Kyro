"""Is the article published, and what was observed after it (FR-5.6, BR-27, BR-34, BR-45, FT-86,
D-086).

- After every crawl of the brand's site, each exported article that is not yet found is looked
  for on the brand's pages: a page that holds its summary and most of its paragraphs is the
  article ("Applied detected"). Pasting the live URL is the fallback: the address must be on the
  brand's own site, Kyro reads it with its SSRF-safe fetcher and robots.txt, and an unreachable
  page or one without the article is refused.
- The owner confirms; the topic is Done.
- The weekly job then compares the target questions' mention rate before and after the week it
  was found, with 95% Wilson bands, after at least two full weekly snapshots. A higher rate with
  bands apart sets the topic to Verified (by the system, BR-34); otherwise it stays Done with
  "No visible change yet". The words are "observed after you published", never "caused". An
  article is not part of the held-out verdicts (D-086), so there is no unchanged control here.
"""

import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field

from kyro_api.auth import CurrentUser
from kyro_api.blog.drafts import load_draft
from kyro_api.blog.review import blocks_of
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.crawler.extract import extract
from kyro_api.crawler.network import Fetcher, FetchError, Page, public_url
from kyro_api.crawler.robots import Robots
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve.factguard import PLACEHOLDERS
from kyro_api.improve.live import (
    HIDDEN,
    WEEKS_BEFORE,
    Rate,
    State,
    WeekPoint,
    _normal,
    _rate,
    observe,
    within_history,
)

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
FEATURE = "blog_writer"
SHARE_OF_PARAGRAPHS = 0.6  # Owners edit before publishing; most of it must still be there.
MIN_MATCHED = 2  # The summary alone is on listing pages and in excerpts: it is not enough.
MAX_PAGES = 2_000
WEEKS_OBSERVED_AFTER = 4  # Mirrors the 4 weeks before; the result is then fixed.
_PREFIX = re.compile(r"^(?:[-*+]\s+|\d+[.)]\s+|>+\s*)")
_MARKS = re.compile(r"[*_`>]+|!\[[^\]]*\]\([^)]*\)|\[([^\]]*)\]\([^)]*\)")
_TABLE = re.compile(r"^\|.*\|$|^[|:\- ]+$")


def _passage(text: str) -> str:
    """The words a reader sees: no list or quote prefix, no Markdown marks, links as their text,
    images left out (their alt text is not page text)."""
    return _normal(_MARKS.sub(lambda m: m.group(1) or " ", _PREFIX.sub("", text)))


def _paragraphs(body: str) -> list[str]:
    """The article's passages a page must show. Table rows are left out (a page shows their
    cells apart), and so are passages that still hold a placeholder: the owner replaces them."""
    found = [
        _passage(text)
        for kind, _, text in blocks_of(body)
        if kind == "paragraph"
        and not _TABLE.match(text)
        and not any(p in text for p in PLACEHOLDERS)
    ]
    return [p for p in found if len(p.split()) >= 4]


def coverage(page_text: str, paragraphs: list[str]) -> float:
    """0 when the page is not the article; otherwise the share of the page's words that are the
    article's, so the article's own page beats a listing or index that also holds it."""
    if len(paragraphs) < MIN_MATCHED:
        return 0.0
    page = _normal(page_text)
    if paragraphs[0] not in page:
        return 0.0
    matched = [p for p in paragraphs if p in page]
    if len(matched) < max(MIN_MATCHED, SHARE_OF_PARAGRAPHS * len(paragraphs)):
        return 0.0
    return min(1.0, sum(len(p.split()) for p in matched) / max(1, len(page.split())))


def is_published(page_text: str, body: str) -> bool:
    """The summary (the first paragraph) and most paragraphs, at least two, are on the page."""
    return coverage(page_text, _paragraphs(body)) > 0


def detect(connection: Connection, brand_id: UUID) -> int:
    """After a crawl: marks the brand's exported articles now on one of its pages. When several
    pages hold one, the page that is most nearly only the article wins."""
    drafts = connection.execute(
        "select id, body from article_drafts where brand_id = %s and exported_at is not null "
        "and detected_at is null and discarded_at is null",
        (brand_id,),
    ).fetchall()
    if not drafts:
        return 0
    pages = connection.execute(
        "select id, url, coalesce(text, '') from pages where brand_id = %s "
        "and competitor_id is null and gone_at is null order by first_seen_at desc limit %s",
        (brand_id, MAX_PAGES),
    ).fetchall()
    found = 0
    for draft_id, body in drafts:
        paragraphs = _paragraphs(body)
        scored = [(coverage(p[2], paragraphs), p) for p in pages]
        best = max(scored, key=lambda pair: pair[0], default=(0.0, None))
        page = best[1] if best[0] > 0 else None
        if page is not None:
            found += connection.execute(
                "update article_drafts set detected_at = now(), live_page_id = %s, "
                "live_url = %s where id = %s and detected_at is null",
                (page[0], page[1], draft_id),
            ).rowcount
    return found


# Verification ----------------------------------------------------------------------------------


class Observation(BaseModel):
    draft_id: UUID
    detected_at: datetime | None
    questions: list[str]
    state: State
    weeks_after: int
    before: Rate
    after: Rate
    weekly: list[WeekPoint]
    note: str  # Plain words; never a cause.


def weekly_points(
    connection: Connection, brand_id: UUID, prompt_ids: list[UUID], detected: datetime | None
) -> tuple[list[str], list[WeekPoint]]:
    """The target questions, and their weekly mention counts on the engines measured both
    before and after `detected`. Shared with Page Builder (FR-6.8)."""
    # Only engines measured both before and after it went live count: a plan change that adds
    # or drops an engine must not read as a change in mentions.
    engines = [e for (e,) in connection.execute(
        "select engine from probe_runs where brand_id = %s and prompt_id = any(%s) "
        "and spot_check_id is null and run_no = 1 and status = 'succeeded' "
        "group by engine having bool_or(week < date_trunc('week', coalesce(%s, now()))::date) "
        "and (%s::timestamptz is null "
        "or bool_or(week > date_trunc('week', %s::timestamptz)::date))",
        (brand_id, prompt_ids, detected, detected, detected),
    )]  # fmt: skip
    questions = [q for (q,) in connection.execute(
        "select text from prompts where brand_id = %s and id = any(%s) order by text",
        (brand_id, prompt_ids),
    )]  # fmt: skip
    weekly = [
        WeekPoint(week=w, answers=a, mentioned=m)
        for w, a, m in connection.execute(
            "select r.week, count(*), count(*) filter (where exists (select from mentions m "
            "where m.run_id = r.id and m.is_own)) from probe_runs r where r.brand_id = %s "
            "and r.prompt_id = any(%s) and r.spot_check_id is null and r.run_no = 1 "
            "and r.status = 'succeeded' and r.parsed_at is not null and r.engine = any(%s) "
            # A question added after it went live has nothing to compare with.
            "and (%s::timestamptz is null or exists (select from probe_runs b "
            "where b.prompt_id = r.prompt_id and b.run_no = 1 and b.spot_check_id is null "
            "and b.status = 'succeeded' "
            "and b.week < date_trunc('week', %s::timestamptz)::date)) "
            "group by r.week order by r.week",
            (brand_id, prompt_ids, engines, detected, detected),
        )
    ]
    return questions, weekly


def observation(connection: Connection, brand_id: UUID, draft_id: UUID) -> Observation:
    row = connection.execute(
        "select detected_at, prompt_ids from article_drafts where brand_id = %s and id = %s "
        "and discarded_at is null",
        (brand_id, draft_id),
    ).fetchone()
    if row is None:
        raise problem(404, "draft_not_found", "We can't find this draft.")
    detected, prompt_ids = row
    questions, weekly = weekly_points(connection, brand_id, prompt_ids, detected)
    if detected is None:
        state: State = "not_live"
        note = "Not found on your site yet. We look after every crawl, or paste its address."
        before, after = _rate(weekly[-WEEKS_BEFORE:]), _rate([])
        return Observation(draft_id=draft_id, detected_at=None, questions=questions,
                           state=state, weeks_after=0, before=before, after=after,
                           weekly=weekly, note=note)  # fmt: skip
    this_week = datetime.now(UTC).date() - timedelta(days=datetime.now(UTC).weekday())
    state, note, before, after, weeks = observe(
        weekly, detected, until=this_week, max_after=WEEKS_OBSERVED_AFTER
    )
    if state in ("higher_after", "lower_after"):
        note = (f"Observed after you published: the target questions mention you "
                f"{'more' if state == 'higher_after' else 'less'} often than before. This is "
                "an observation, not proof of cause: other changes and the engines' own "
                "updates also count.")  # fmt: skip
    if not prompt_ids:
        note = "This article has no target questions, so there is nothing to compare."
    return Observation(draft_id=draft_id, detected_at=detected, questions=questions,
                       state=state, weeks_after=weeks, before=before, after=after,
                       weekly=weekly, note=note)  # fmt: skip


def to_verify(connection: Connection) -> list[UUID]:
    """Brands with a confirmed article whose topic is Done: the weekly job checks them."""
    return [b for (b,) in connection.execute(
        "select distinct d.brand_id from article_drafts d join tasks t on t.id = d.task_id "
        "where d.confirmed_at is not null and d.discarded_at is null and t.status = 'done'"
    )]  # fmt: skip


def verify(connection: Connection, brand_id: UUID) -> int:
    """The weekly job: a confirmed article whose target questions are mentioned more often
    after it was found, with bands apart, is Verified (BR-34: only the system sets it)."""
    done = connection.execute(
        "select d.id, d.task_id from article_drafts d join tasks t on t.id = d.task_id "
        "where d.brand_id = %s and d.confirmed_at is not null and d.discarded_at is null "
        "and t.status = 'done'",
        (brand_id,),
    ).fetchall()
    verified = 0
    for draft_id, task_id in done:
        if observation(connection, brand_id, draft_id).state != "higher_after":
            continue
        with connection.transaction():
            moved = connection.execute(
                "update tasks set status = 'verified' where id = %s and status = 'done' "
                "returning id",
                (task_id,),
            ).fetchone()
            if moved:
                connection.execute(
                    "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                    "values (%s, %s, 'done', 'verified', 'system')",
                    (brand_id, task_id),
                )
                verified += 1
    return verified


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}/blog", tags=["blog"])
DraftId = Annotated[UUID, Path()]


def get_fetcher() -> Fetcher:
    return Fetcher()


class LiveUrl(Input):
    url: str = Field(min_length=8, max_length=2048)


class Live(BaseModel):
    draft_id: UUID
    live_url: str | None
    detected_at: datetime | None
    confirmed_at: datetime | None
    task_status: Literal["open", "in_progress", "done", "verified"] | None  # None: own topic.


def _live(connection: Connection, brand_id: UUID, draft_id: UUID) -> Live:
    row = connection.execute(
        "select d.live_url, d.detected_at, d.confirmed_at, t.status from article_drafts d "
        "left join tasks t on t.id = d.task_id where d.brand_id = %s and d.id = %s",
        (brand_id, draft_id),
    ).fetchone()
    assert row is not None  # noqa: S101
    return Live(draft_id=draft_id, live_url=row[0], detected_at=row[1], confirmed_at=row[2],
                task_status=row[3])  # fmt: skip


def _own_site(url: str, domain: str) -> bool:
    """The brand's own host, with or without www. Subdomains such as blog.<domain> are refused:
    the crawl reads only the brand's host, so detection there could never agree."""
    try:
        host = urlsplit(public_url(url)).hostname or ""
    except FetchError:
        return False
    return host.casefold().removeprefix("www.") == domain.casefold().removeprefix("www.")


def _read_own_page(fetcher: Fetcher, url: str, domain: str) -> Page:
    robots = Robots(fetcher)

    def allowed(address: str) -> bool:
        # Every hop, redirects too: our own site, and robots.txt read and allowing it. When the
        # file cannot be read, the crawler reads only the home page; so does this check.
        if not _own_site(address, domain):
            return False
        rules = robots.rules(address)
        return rules.reachable and rules.allows(address)

    try:
        if not robots.rules(url).reachable:
            raise problem(422, "robots_unreadable", "We could not read your robots.txt, so "
                          "Kyro does not read the page. Try again later.")  # fmt: skip
        if not allowed(url):
            raise problem(422, "robots_blocked", "Your robots.txt does not let Kyro read it.")
        page = fetcher.get(url, allow=allowed, accept="text/html")
    except FetchError:
        raise problem(422, "url_unreachable", "We could not open that address.") from None
    if page.status != 200:
        raise problem(422, "url_unreachable", "We could not open that address.")
    return page


@router.post("/drafts/{draft_id}/live-url", operation_id="setArticleLiveUrl",
             responses=responses(401, 402, 403, 404, 409, 422, 429))  # fmt: skip
def set_live_url(
    draft_id: DraftId,
    body: LiveUrl,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    fetcher: Annotated[Fetcher, Depends(get_fetcher)],
) -> Live:
    """The fallback when the crawl has not found it: the owner pastes the address. It must be
    on the brand's own site and hold the article (FR-5.6: an unreachable URL is refused)."""
    limits(connection, user).require(FEATURE)
    draft = load_draft(connection, brand.id, draft_id)
    domain = connection.execute("select domain from brands where id = %s", (brand.id,)).fetchone()
    if domain is None or not _own_site(body.url, str(domain[0])):
        raise problem(422, "not_your_site", "Paste an address on your own website.")
    # One check at a time for a brand: each holds a connection while it reads the page. The
    # connection autocommits, so this is a session lock, released below whatever happens.
    key = (f"article-live:{brand.id}",)
    taken = connection.execute(
        "select pg_try_advisory_lock(hashtextextended(%s, 0))", key
    ).fetchone()
    if not taken or not taken[0]:
        raise problem(429, "check_in_progress", "Another check is running. Try again shortly.")
    try:
        page = _read_own_page(fetcher, body.url, str(domain[0]))
    finally:
        connection.execute("select pg_advisory_unlock(hashtextextended(%s, 0))", key)
    text = extract(page.url, page.body, page.headers.get("content-type", "")).text
    if len(_paragraphs(draft.body)) < MIN_MATCHED:
        raise problem(409, "article_too_short", "This article is too short to recognise on a "
                      "page. Confirm it yourself once it is published.")  # fmt: skip
    if not is_published(text, draft.body):
        raise problem(409, "article_not_on_page", "We could not find the article on that page.")
    connection.execute(
        "update article_drafts set detected_at = coalesce(detected_at, now()), live_url = %s, "
        "live_page_id = coalesce((select id from pages where brand_id = %s "
        "and competitor_id is null and url = %s limit 1), live_page_id), "
        "export_kind = coalesce(export_kind, 'copy'), "
        "exported_at = coalesce(exported_at, now()) where id = %s and discarded_at is null",
        (page.url, brand.id, page.url, draft_id),
    )
    return _live(connection, brand.id, draft_id)


@router.post("/drafts/{draft_id}/confirm-published", operation_id="confirmArticlePublished",
             responses=responses(401, 402, 403, 404, 409))  # fmt: skip
def confirm_published(
    draft_id: DraftId, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Live:
    """The owner confirms the article found on their site: the topic is Done. Never Verified."""
    limits(connection, user).require(FEATURE)
    draft = load_draft(connection, brand.id, draft_id)
    if draft.detected_at is None:
        raise problem(409, "not_live_yet", "We have not found this article on your site yet.")
    with connection.transaction():
        connection.execute(
            "update article_drafts set confirmed_at = coalesce(confirmed_at, now()) where id = %s",
            (draft_id,),
        )
        if draft.task_id is not None:
            moved = connection.execute(
                "update tasks t set status = 'done' from (select id, status from tasks "
                "where id = %s and brand_id = %s for update) old where t.id = old.id "
                "and old.status in ('open', 'in_progress') returning old.status",
                (draft.task_id, brand.id),
            ).fetchone()
            if moved:
                connection.execute(
                    "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                    "values (%s, %s, %s, 'done', 'user')",
                    (brand.id, draft.task_id, moved[0]),
                )
    return _live(connection, brand.id, draft_id)


@router.get("/drafts/{draft_id}/measure", operation_id="getArticleMeasure",
            responses=responses(401, 403, 404))  # fmt: skip
def get_measure(
    draft_id: DraftId, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Observation:
    """The verification card: before and after, with bands. Readable on every plan, within the
    history that the plan shows (D-139)."""
    found = observation(connection, brand.id, draft_id)
    weekly = within_history(connection, user, found.weekly)
    if weekly or not found.weekly:
        return found.model_copy(update={"weekly": weekly})
    return found.model_copy(update={
        "weekly": [], "before": _rate([]), "after": _rate([]), "weeks_after": 0, "note": HIDDEN,
        "state": "waiting" if found.detected_at else "not_live",
    })  # fmt: skip
