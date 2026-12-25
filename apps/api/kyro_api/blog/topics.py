"""The topics table and the free brief of Blog Writer (FR-5.1, FR-5.2, BR-29, BR-34, BR-35,
FT-39, FT-64, FT-65, D-086).

Topics are the shared tasks of module `blog_writer`. They come from lost questions that no page
answers (diagnosis, AI Queries), from Competitors' topic gaps and from Fix first. Keywords that
rank about #11 to #30 are routed to Improve Pages before a task exists, so they never appear
here. Keyword rows that do not rank arrive with the keyword provider (Phase 12).

Opening a topic or its brief spends no credit, and Free may look at both (view only). Every
competitor name traces to a stored answer or a stored topic gap.
"""

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter
from psycopg.rows import dict_row
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.improve.diagnose import COVERS
from kyro_api.text import fold

router = APIRouter(prefix="/api/brands/{brand_id}/blog", tags=["blog"])
Connection = psycopg.Connection[Any]
Priority = Literal["high", "medium", "low"]
Status = Literal["open", "in_progress", "done", "verified"]
Source = Literal["prompt", "topic", "fix_first", "keyword", "user"]
Language = Literal["en", "ur-Latn", "ur"]
Format = Literal["how_to", "listicle", "comparison", "guide"]
LANGUAGES: tuple[Language, ...] = ("en", "ur-Latn", "ur")
FORMATS: tuple[Format, ...] = ("how_to", "listicle", "comparison", "guide")
MAX_PROMPTS = 5  # Target prompts offered in the brief.
MIN_SHARED_WORDS = 2  # Content words a related question shares with the topic.
_PREFIX = "Cover a new topic: "
# Words that say nothing about a topic, in English and Roman Urdu.
_STOP = frozenset(
    "the and for with from that this what which who how why when where are was were does did "
    "can will your you our near best top good cost price prices much many any have has get "
    "kya hai hain kaise kahan kitna kitni ka ki ke mein se aur".split()
)


class Topic(BaseModel):
    task_id: UUID
    topic: str
    source: Source
    competitors: list[str]  # Named in the stored answers instead of the brand, or in the gap.
    priority: Priority
    status: Status
    why: list[str]
    draft_id: UUID | None  # "Open" instead of "Generate" when a draft exists.
    created_at: datetime


class Topics(BaseModel):
    topics: list[Topic]
    data_as_of: datetime | None  # The latest diagnosis or topic-gap count.


_TOPICS = """
select t.id as task_id, t.source, t.title, t.prompt_id, q.text as prompt_text, t.priority,
  t.status, t.why, t.created_at, d.id as draft_id,
  coalesce((select array_agg(k.name order by k.name) from competitors k
            where k.id = any(g.competitor_ids)),
           -- "Cover this topic": the competitor that added the page (D-121).
           (select array_agg(distinct coalesce(k.name, k.domain)) from competitor_pages_seen s
            join competitors k on k.id = s.competitor_id
            where t.source = 'topic' and s.brand_id = t.brand_id and s.url = t.target_url),
           '{}') as gap_competitors
from tasks t
left join prompts q on q.id = t.prompt_id
left join article_drafts d on d.task_id = t.id and d.discarded_at is null
left join topic_gaps g on g.brand_id = t.brand_id and g.dedupe_key = t.dedupe_key
  and t.source = 'topic'
where t.brand_id = %(brand)s and t.module = 'blog_writer' and t.dismissed_at is null
  and (%(task)s::uuid is null or t.id = %(task)s)
order by t.status in ('done', 'verified'),
  case t.priority when 'high' then 0 when 'medium' then 1 else 2 end, t.created_at, t.id
"""

# The businesses named instead of the brand in the latest week of each question's answers.
_NAMED = """
select r.prompt_id, array_agg(distinct m.name order by m.name)
from probe_runs r join mentions m on m.run_id = r.id and not m.is_own
where r.brand_id = %(brand)s and r.prompt_id = any(%(prompts)s) and r.status = 'succeeded'
  and r.week = (select max(x.week) from probe_runs x where x.prompt_id = r.prompt_id
                and x.status = 'succeeded')
group by r.prompt_id
"""


def _topic(row: dict[str, Any]) -> str:
    if row["prompt_text"]:
        return str(row["prompt_text"])
    return str(row["title"]).removeprefix(_PREFIX)


def _load(connection: Connection, brand_id: UUID, task_id: UUID | None = None) -> list[Topic]:
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(_TOPICS, {"brand": brand_id, "task": task_id}).fetchall()
        prompts = [row["prompt_id"] for row in rows if row["prompt_id"]]
        named = dict(
            connection.execute(_NAMED, {"brand": brand_id, "prompts": prompts}).fetchall()
            if prompts
            else []
        )
    return [
        Topic(
            task_id=row["task_id"], topic=_topic(row), source=row["source"],
            competitors=list(named.get(row["prompt_id"], [])) or list(row["gap_competitors"]),
            priority=row["priority"], status=row["status"], why=row["why"],
            draft_id=row["draft_id"], created_at=row["created_at"],
        )
        for row in rows
    ]  # fmt: skip


@router.get("/topics", operation_id="listBlogTopics", responses=responses(401, 403, 404))
def list_topics(brand: OwnBrand, user: CurrentUser, connection: Database) -> Topics:
    """FR-5.1: open topics first, High before Medium before Low. With no probe data and no
    topic gaps the list is empty."""
    with user_transaction(connection, user):
        topics = _load(connection, brand.id)
        row = connection.execute(
            "select greatest((select computed_at from diagnosis_runs where brand_id = %(b)s), "
            "(select computed_at from topic_gap_counts where brand_id = %(b)s))",
            {"b": brand.id},
        ).fetchone()
    return Topics(topics=topics, data_as_of=row[0] if row else None)


# The brief ---------------------------------------------------------------------------------


class ExistingPage(BaseModel):
    page_id: UUID
    url: str
    title: str
    coverage: Literal["covers", "partial"]


class TargetPrompt(BaseModel):
    id: UUID
    text: str
    lost: bool | None  # The latest answers of every engine left the brand out.
    selected: bool


class Costs(BaseModel):
    """From the credit costs configuration (BR-7); never written into the screen."""

    article: int
    article_refresh: int
    suggest_metadata: int


class Brief(BaseModel):
    task_id: UUID
    topic: str
    source: Source
    why: list[str]
    competitors: list[str]
    # FR-5.2: a page that already covers the topic. Improve it instead of writing a duplicate.
    existing_page: ExistingPage | None
    prompts: list[TargetPrompt]
    city: str | None
    languages: list[Language]
    formats: list[Format]
    costs: Costs
    facts: int  # Live facts in the evidence store that the article may use.
    draft_id: UUID | None


def _words(text: str) -> set[str]:
    return {w.removesuffix("s") for w in fold(text).split() if len(w) > 2 and w not in _STOP}


def _existing(connection: Connection, brand_id: UUID, task_id: UUID) -> ExistingPage | None:
    with connection.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute(
            """
            select p.id as page_id, p.url, coalesce(p.title, '') as title, 'covers' as coverage
            from tasks t join prompt_coverage c on c.prompt_id = t.prompt_id
              and c.brand_id = t.brand_id
            join pages p on p.id = c.page_id and p.gone_at is null
            where t.id = %(task)s and t.brand_id = %(brand)s and c.similarity >= %(covers)s
            union all
            select p.id, p.url, coalesce(p.title, ''), 'partial'
            from tasks t join topic_gaps g on g.brand_id = t.brand_id
              and g.dedupe_key = t.dedupe_key and t.source = 'topic' and g.coverage = 'partial'
            join pages p on p.id = g.nearest_page_id and p.gone_at is null
            where t.id = %(task)s and t.brand_id = %(brand)s
            limit 1
            """,
            {"task": task_id, "brand": brand_id, "covers": COVERS},
        ).fetchone()
    return ExistingPage.model_validate(found) if found else None


def _prompts(
    connection: Connection, brand_id: UUID, topic: str, own: UUID | None
) -> list[TargetPrompt]:
    """The task's own question, then active questions that share words with the topic, lost
    ones first. All start selected; the owner may untick them."""
    rows = connection.execute(
        "select q.id, q.text, c.lost from prompts q left join prompt_coverage c "
        "on c.prompt_id = q.id and c.brand_id = q.brand_id "
        "where q.brand_id = %s and q.status = 'active' order by q.created_at, q.id",
        (brand_id,),
    ).fetchall()
    wanted = _words(topic)
    ranked = sorted(
        (
            (len(wanted & _words(text)), lost, prompt_id, text)
            for prompt_id, text, lost in rows
            if prompt_id != own
        ),
        key=lambda r: (-r[0], not r[1]),
    )
    found = [TargetPrompt(id=p, text=t, lost=lost, selected=True)
             for p, t, lost in rows if p == own]  # fmt: skip
    for shared, lost, prompt_id, text in ranked:
        if len(found) >= MAX_PROMPTS or shared < MIN_SHARED_WORDS:
            break
        found.append(TargetPrompt(id=prompt_id, text=text, lost=lost, selected=True))
    return found


def costs(connection: Connection) -> Costs:
    prices = dict(
        connection.execute(
            "select action, credits from credit_costs "
            "where action in ('article', 'article_refresh', 'suggest_metadata')"
        ).fetchall()
    )
    return Costs.model_validate(prices)


@router.get(
    "/topics/{task_id}/brief", operation_id="getBlogBrief", responses=responses(401, 403, 404)
)
def get_brief(task_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database) -> Brief:
    """FR-5.2: why this topic, the existing-page check, the target prompts, the choices and the
    cost, before anything is spent. Opening it costs no credit (FT-65)."""
    with user_transaction(connection, user):
        found = _load(connection, brand.id, task_id)
        if not found:
            raise problem(404, "topic_not_found", "We can't find this topic.")
        topic = found[0]
        own = connection.execute("select prompt_id from tasks where id = %s", (task_id,)).fetchone()
        city = connection.execute("select city from brands where id = %s", (brand.id,)).fetchone()
        facts = connection.execute(
            "select count(*) from evidence_items where brand_id = %s "
            "and deleted_at is null and gone_at is null",
            (brand.id,),
        ).fetchone()
        return Brief(
            task_id=task_id, topic=topic.topic, source=topic.source, why=topic.why,
            competitors=topic.competitors, existing_page=_existing(connection, brand.id, task_id),
            prompts=_prompts(connection, brand.id, topic.topic, own[0] if own else None),
            city=city[0] if city else None, languages=list(LANGUAGES), formats=list(FORMATS),
            costs=costs(connection), facts=int(facts[0]) if facts else 0,
            draft_id=topic.draft_id,
        )  # fmt: skip
