"""Writing an article for one topic: reserve, write, check, save and charge (FR-5.2, BR-7, BR-12,
BR-25, BR-46, UC-11, FT-19, D-062, D-086).

Money follows Improve Pages' rewrites (`kyro_api.improve.generation`) and `kyro_api.credits`:

- The API reserves the price of an article (or a refresh) from `credit_costs` before queuing the
  job. A retry with the same idempotency key returns the same job and never reserves twice.
- The worker writes, runs every passage through the fact guard, and saves the draft, its new
  version and the charge in one transaction. An article that is not delivered (see
  `review.Article.delivered`), a provider failure, the spend cap or any error releases the
  credits and saves nothing.

Kyro never publishes the article (BR-19): the owner copies, downloads or opens a pull request.
"""

import re
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from kyro_api import credits, jobs
from kyro_api.auth import CurrentUser
from kyro_api.blog import pack as packs
from kyro_api.blog.review import Article, review
from kyro_api.blog.topics import Format, Language, _load
from kyro_api.blog.writing import highest_cost, write_article
from kyro_api.brands import Input, OwnBrand, Queue, limits
from kyro_api.db import Database
from kyro_api.entitlements import Entitlements, load
from kyro_api.errors import problem, responses
from kyro_api.improve.evidence import text_key
from kyro_api.improve.factguard import GUARD_VERSION
from kyro_api.improve.generation import (
    _PAID_FAILURES,
    MAX_REJECTED_ATTEMPTS,
    _finish,
    _release_if_held,
    not_queued,
)
from kyro_api.improve.writer import Writer
from kyro_api.measure.provider import ProviderError
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
ARTICLE = "article"
REFRESH = "article_refresh"
MAX_FACTS_FIRST = 5
NOT_DELIVERED = "article_not_delivered"  # Too much of it failed the fact guard.
# Failures the provider may still have billed: they count toward the daily attempt cap.
_COUNTED = (*_PAID_FAILURES, NOT_DELIVERED, "provider_timeout", "provider_connection",
            "provider_bad_answer")  # fmt: skip


class Brief(Input):
    format: Format = "how_to"
    language: Language = "en"
    city: str | None = Field(default=None, max_length=100)
    prompt_ids: list[UUID] = Field(default=[], max_length=10)
    # FR-5.2: the owner's own facts, added to the evidence list before writing.
    facts_first: list[Annotated[str, Field(min_length=3, max_length=500)]] = Field(
        default=[], max_length=MAX_FACTS_FIRST
    )
    allow_external: bool = False  # Off by default: facts with a source URL only when on.


class GenerateArticle(Brief):
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")
    refresh: bool = False  # Regenerate the topic's draft; its text stays in the history.


def _key(task_id: UUID, request_key: str) -> str:
    return f"article:{task_id}:{request_key}"


def _add_facts(connection: Connection, brand_id: UUID, facts: list[str]) -> None:
    """Owner-provided facts from the brief. A fact already in the list (or deleted by the
    owner) is left as it is."""
    for fact in facts:
        key = text_key(fact)
        if key:
            connection.execute(
                "insert into evidence_items (brand_id, source, text, text_key) "
                "values (%s, 'user', %s, %s) on conflict do nothing",
                (brand_id, fact, key),
            )


def start(
    connection: Connection,
    rights: Entitlements,
    *,
    brand_id: UUID,
    task_id: UUID,
    key: str,
    brief: Brief,
    refresh: bool,
) -> UUID:
    """Reserves the credits and records the job; the caller queues it. 402 without the feature
    or the credits, 404 for an unknown topic, 409 when the topic already has a draft (refresh
    it instead) or has none to refresh."""
    rights.require("blog_writer")
    topic = _load(connection, brand_id, task_id)
    if not topic:
        raise problem(404, "topic_not_found", "We can't find this topic.")
    retried = connection.execute(
        "select j.id from opt_jobs j join credit_reservations r on r.id = j.reservation_id "
        "where j.brand_id = %s and j.task_id = %s and r.idempotency_key = %s",
        (brand_id, task_id, _key(task_id, key)),
    ).fetchone()
    if retried:
        return UUID(str(retried[0]))
    draft = connection.execute(
        "select id, mode from article_drafts where task_id = %s and discarded_at is null",
        (task_id,),
    ).fetchone()
    if refresh and (draft is None or draft[1] != "generated"):
        raise problem(409, "nothing_to_refresh", "This topic has no generated article yet.")
    if not refresh and draft is not None:
        raise problem(409, "draft_exists", "This topic already has a draft. Open it instead.")
    prompts = {row[0] for row in connection.execute(
        "select id from prompts where brand_id = %s and id = any(%s) and status <> 'removed'",
        (brand_id, brief.prompt_ids),
    )}  # fmt: skip
    if set(brief.prompt_ids) - prompts:
        raise problem(404, "question_not_found", "We can't find one of the target questions.")
    rejected = connection.execute(
        "select count(*) from opt_jobs where task_id = %s and error_code = any(%s) "
        "and finished_at > now() - interval '1 day'",
        (task_id, list(_COUNTED)),
    ).fetchone()
    if rejected and rejected[0] >= MAX_REJECTED_ATTEMPTS:
        raise problem(
            429, "too_many_attempts",
            "Kyro could not write a safe article for this topic today. Add facts to your "
            "evidence list, or try again tomorrow.",
        )  # fmt: skip
    if connection.execute(
        "select 1 from opt_jobs where task_id = %s and status in ('queued', 'running')", (task_id,)
    ).fetchone():
        raise problem(409, "generation_in_progress", "Kyro is already writing this article.")
    # The owner's facts first: if this fails, nothing is reserved.
    with connection.transaction():
        _add_facts(connection, brand_id, brief.facts_first)
    action = REFRESH if refresh else ARTICLE
    reservation = credits.reserve(
        connection, rights, brand_id=brand_id, action=action, quantity=1, key=_key(task_id, key)
    )
    stored = brief.model_dump(mode="json") | {
        "refresh": refresh,
        "draft_id": str(draft[0]) if draft else None,
    }
    try:
        row = connection.execute(
            "insert into opt_jobs (brand_id, task_id, type, reservation_id, brief) "
            "values (%s, %s, %s, %s, %s) on conflict (reservation_id) do nothing returning id",
            (brand_id, task_id, action, reservation.id, Jsonb(stored)),
        ).fetchone()
    except psycopg.errors.UniqueViolation:  # Another request started one a moment ago.
        _release_if_held(connection, reservation.id, "generation_in_progress")
        raise problem(
            409, "generation_in_progress", "Kyro is already writing this article."
        ) from None
    if row is None:
        row = connection.execute(
            "select id from opt_jobs where reservation_id = %s and brand_id = %s and task_id = %s",
            (reservation.id, brand_id, task_id),
        ).fetchone()
        if row is None:  # The key was used for something else of this account.
            raise problem(409, "key_reused", "This request was already used for something else.")
    with connection.transaction():
        moved = connection.execute(
            "update tasks set status = 'in_progress' where id = %s and status = 'open' "
            "returning id",
            (task_id,),
        ).fetchone()
        if moved:
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, 'open', 'in_progress', 'user')",
                (brand_id, task_id),
            )
    return UUID(str(row[0]))


def _names(
    connection: Connection, brand_id: UUID, extra: list[str], questions: list[str]
) -> list[str]:
    """Names the article may use: the brand's own, its city and category, and the words of the
    target questions without any competitor's name in them (the prompt names no other
    business, and the guard must not let one through because a question had it)."""
    row = connection.execute(
        "select coalesce(name, ''), aliases, coalesce(city, ''), coalesce(category, '') "
        "from brands where id = %s",
        (brand_id,),
    ).fetchone()
    found = [row[0], *row[1], row[2], row[3]] if row else []
    rivals = [
        name
        for competitor in connection.execute(
            "select coalesce(name, ''), aliases, split_part(domain, '.', 1) from competitors "
            "where brand_id = %s",
            (brand_id,),
        )
        for name in [competitor[0], *competitor[1], competitor[2]]
        if len(name) >= 3
    ]
    cleaned = []
    for question in questions:
        for rival in rivals:
            question = re.sub(re.escape(rival), " ", question, flags=re.IGNORECASE)
        cleaned.append(question)
    return [n for n in [*found, *extra, *cleaned] if n.strip()]


class DraftGoneError(credits.NothingDeliveredError):
    """The topic's draft changed while the article was being written: the draft was discarded
    (refresh) or the owner started their own (new article). Nothing is saved or charged."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _draft_state(connection: Connection, job: dict[str, Any]) -> None:
    """Checked before the paid call, so a draft that changed costs nothing to find out."""
    brief = job["brief"]
    draft = connection.execute(
        "select id from article_drafts where task_id = %s and discarded_at is null",
        (job["task_id"],),
    ).fetchone()
    if brief["refresh"] and (draft is None or str(draft[0]) != brief["draft_id"]):
        raise DraftGoneError("draft_discarded")
    if not brief["refresh"] and draft is not None:
        raise DraftGoneError("draft_exists")


def _save(connection: Connection, job: dict[str, Any], article: Article, digest: str) -> UUID:
    brief = job["brief"]
    values = {
        "brand": job["brand_id"], "task": job["task_id"], "job": job["id"],
        "language": brief["language"], "title": article.title, "body": article.body,
        "seo": Jsonb(article.seo), "topic": job["topic"][:300], "format": brief["format"],
        "city": brief["city"], "prompts": brief["prompt_ids"], "digest": digest,
        "passages": Jsonb([p.stored() for p in article.passages]), "guard": GUARD_VERSION,
    }  # fmt: skip
    if brief["refresh"]:
        row = connection.execute(
            """
            update article_drafts set job_id = %(job)s, language = %(language)s,
              title = %(title)s, body = %(body)s, seo = %(seo)s, format = %(format)s,
              city = %(city)s, prompt_ids = %(prompts)s, evidence_hash = %(digest)s,
              passages = %(passages)s, guard_version = %(guard)s, version = version + 1
            where id = %(draft)s and task_id = %(task)s and discarded_at is null
            returning id, version
            """,
            values | {"draft": brief["draft_id"]},
        ).fetchone()
        if row is None:  # Discarded while it was being written: keep nothing, charge nothing.
            raise DraftGoneError("draft_discarded")
        label = "refreshed"
    else:
        try:
            with connection.transaction():
                row = _insert(connection, values)
        except psycopg.errors.UniqueViolation:  # The owner started their own draft meanwhile.
            raise DraftGoneError("draft_exists") from None
        label = "generated"
    assert row is not None  # noqa: S101
    connection.execute(
        "insert into article_versions (brand_id, draft_id, version, label, title, body, seo) "
        "values (%s, %s, %s, %s, %s, %s, %s)",
        (job["brand_id"], row[0], row[1], label, article.title, article.body, Jsonb(article.seo)),
    )
    return UUID(str(row[0]))


def _insert(connection: Connection, values: dict[str, Any]) -> Any:
    return connection.execute(
        """
            insert into article_drafts (brand_id, task_id, job_id, mode, language, title, body,
              seo, topic, format, city, prompt_ids, evidence_hash, passages, guard_version)
            values (%(brand)s, %(task)s, %(job)s, 'generated', %(language)s, %(title)s,
              %(body)s, %(seo)s, %(topic)s, %(format)s, %(city)s, %(prompts)s, %(digest)s,
              %(passages)s, %(guard)s)
            returning id, version
            """,
        values,
    ).fetchone()


def run(connection: Connection, job_id: UUID, *, writer: Writer, guard: SpendGuard) -> str:
    """The worker's part. Safe to run twice: a settled job is left alone, and a job another
    worker holds is skipped. Returns the job's status."""
    with connection.cursor(row_factory=dict_row) as cursor:
        job = cursor.execute(
            "select j.id, j.brand_id, j.task_id, j.type, j.status, j.reservation_id, j.brief, "
            "r.user_id, r.idempotency_key as key from opt_jobs j "
            "join credit_reservations r on r.id = j.reservation_id where j.id = %s "
            "and j.type in ('article', 'article_refresh')",
            (job_id,),
            prepare=False,
        ).fetchone()
    if job is None:
        return "missing"
    if job["status"] in ("succeeded", "failed"):
        return str(job["status"])
    started = connection.execute(
        "update opt_jobs set status = 'running' where id = %s and status in ('queued', 'running') "
        "returning id",
        (job_id,),
    ).fetchone()
    if started is None:  # Another worker settled it since it was read.
        return "settled"
    written: dict[str, Any] = {}

    def generate() -> Article:
        brief = job["brief"]
        found = _load(connection, job["brand_id"], job["task_id"]) if job["task_id"] else []
        if not found:
            raise LookupError("topic gone")
        job["topic"] = found[0].topic
        _draft_state(connection, job)
        pack = packs.build(
            connection, job["brand_id"], topic=found[0].topic, format=brief["format"],
            language=brief["language"], city=brief["city"],
            prompt_ids=[UUID(p) for p in brief["prompt_ids"]],
            external=brief["allow_external"],
        )  # fmt: skip
        proposal, _ = guard.paid(
            lambda: write_article(writer, pack),
            usage_of=lambda reply: reply[1],
            payer=Payer(job["user_id"], job["brand_id"]),
            purpose=job["type"],
            provider=writer.provider,
            model=writer.model,
            highest_cost=highest_cost(writer),
        )
        names = _names(connection, job["brand_id"], [brief["city"] or ""], list(pack.prompts))
        written["digest"] = packs.digest(pack.evidence)
        written["article"] = article = review(
            proposal, pack.evidence, names=names, topic=found[0].topic
        )
        return article

    def save(transaction: Connection, article: Article) -> int:
        if not article.delivered:
            return 0
        written["draft"] = _save(transaction, job, article, written["digest"])
        _finish(transaction, job_id, None)
        return 1

    error: str | None = None
    try:
        rights = load(connection, job["user_id"])
        credits.run_metered(
            connection, rights, brand_id=job["brand_id"], action=job["type"], quantity=1,
            key=job["key"], generate=generate, save=save,
        )  # fmt: skip
        log.info("article_written", job_id=str(job_id), draft_id=str(written["draft"]))
        return "succeeded"
    except credits.GenerationInProgressError:
        return "running"
    except credits.ReservationSettledError as settled:
        error = None if settled.reservation.state == "charged" else "not_delivered"
    except DraftGoneError as gone:
        error = gone.code
    except credits.NothingDeliveredError:
        error = NOT_DELIVERED
    except SpendCapReachedError:
        error = "spend_cap_reached"
    except ProviderError as failure:
        error = failure.code
    except LookupError:
        error = "no_target"
    except HTTPException as refused:
        _release_if_held(connection, job["reservation_id"], "plan_changed")
        error = str(refused.detail.get("code") if isinstance(refused.detail, dict) else "refused")
    except Exception:
        _release_if_held(connection, job["reservation_id"], "unexpected_error")
        _finish(connection, job_id, "unexpected_error")
        raise
    _finish(connection, job_id, error)
    if error:
        _reopen(connection, job)
    log.info("article_finished", job_id=str(job_id), error=error)
    return "failed" if error else "succeeded"


def _reopen(connection: Connection, job: dict[str, Any]) -> None:
    """A failed first article leaves the topic as it was: back to open when no draft is in use
    and nothing else is writing it."""
    with connection.transaction():
        moved = connection.execute(
            "update tasks t set status = 'open' where t.id = %s and t.status = 'in_progress' "
            "and not exists (select 1 from article_drafts d where d.task_id = t.id "
            "and d.discarded_at is null) and not exists (select 1 from opt_jobs j "
            "where j.task_id = t.id and j.status in ('queued', 'running')) returning t.id",
            (job["task_id"],),
        ).fetchone()
        if moved:
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, 'in_progress', 'open', 'system')",
                (job["brand_id"], job["task_id"]),
            )


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}/blog", tags=["blog"])


class ArticleJob(BaseModel):
    id: UUID
    task_id: UUID | None
    type: Literal["article", "article_refresh"]
    status: Literal["queued", "running", "succeeded", "failed"]
    error_code: str | None
    credit_state: Literal["reserved", "charged", "released", "refunded"] | None
    credits: int | None
    draft_id: UUID | None  # Set once the article is delivered.
    created_at: datetime
    finished_at: datetime | None


def job_state(connection: Connection, brand_id: UUID, job_id: UUID) -> ArticleJob:
    with connection.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute(
            "select j.id, j.task_id, j.type, j.status, j.error_code, j.created_at, "
            "j.finished_at, r.state as credit_state, r.credits, "
            "(select d.id from article_drafts d where d.job_id = j.id) as draft_id "
            "from opt_jobs j left join credit_reservations r on r.id = j.reservation_id "
            "where j.brand_id = %s and j.id = %s and j.type in ('article', 'article_refresh')",
            (brand_id, job_id),
        ).fetchone()
    if found is None:
        raise problem(404, "job_not_found", "We can't find this job.")
    return ArticleJob.model_validate(found)


@router.post(
    "/topics/{task_id}/generate",
    status_code=202,
    operation_id="generateArticle",
    responses=responses(400, 401, 402, 403, 404, 409, 429, 503),
)
def generate_article(
    task_id: UUID,
    body: GenerateArticle,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> ArticleJob:
    """API-14: write an article (or refresh one) for a topic. The price from the credit costs is
    reserved now, charged only when the article is delivered, and released otherwise. The same
    idempotency key returns the same job."""
    rights = limits(connection, user)
    rights.require("blog_writer")
    if not settings.anthropic_api_key.get_secret_value():
        raise problem(503, "writer_unavailable", "Writing is not switched on yet.")
    brief = Brief.model_validate(body.model_dump(exclude={"idempotency_key", "refresh"}))
    job_id = start(
        connection, rights, brand_id=brand.id, task_id=task_id, key=body.idempotency_key,
        brief=brief, refresh=body.refresh,
    )  # fmt: skip
    if job_state(connection, brand.id, job_id).status == "queued":
        try:
            queue(jobs.GENERATE_ARTICLE, str(job_id))
        except jobs.QueueUnavailableError:
            if not_queued(connection, job_id):
                raise problem(503, "queue_unavailable", "Try again in a minute.") from None
    return job_state(connection, brand.id, job_id)


@router.get("/jobs/{job_id}", operation_id="getArticleJob", responses=responses(401, 403, 404))
def get_job(job_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database) -> ArticleJob:
    return job_state(connection, brand.id, job_id)
