"""Article drafts: open, autosave, version history, restore, free checks, Write my own and discard
(FR-5.3, FR-5.5, BR-12, BR-25, BR-46, UC-32, FT-66, FT-85, D-086).

A draft changes only through these routes, after the entitlement service allows Blog Writer.
Every save is a new row in `article_versions`; restoring copies an old one into a new version, so
nothing is ever overwritten. Saving checks the version the editor started from, so two tabs
cannot silently undo each other.

Discarding a generated draft clears its text and refunds the credits of its latest generation,
but only while nothing was exported: after a copy, a download or a pull request the owner has
the text (D-086).
"""

import re
from urllib.parse import urlsplit
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Path
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationInfo, field_validator

from kyro_api import credits
from kyro_api.auth import CurrentUser
from kyro_api.blog import pack as packs
from kyro_api.blog.checks import Checks, run_checks
from kyro_api.blog.generation import _names
from kyro_api.blog.topics import Format, Language, _load
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses

router = APIRouter(prefix="/api/brands/{brand_id}/blog", tags=["blog"])
Connection = psycopg.Connection[Any]
FEATURE = "blog_writer"
MAX_BODY = 60_000  # Characters: an article of about 8,000 words.
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DraftId = Annotated[UUID, Path()]
# D-087: refunds for discarded articles an account gets in 30 days. A draft can be read and
# copied before it is discarded, so an unlimited refund would make articles free. Reversible;
# the team decides the number (Q-020).
DISCARD_REFUNDS_PER_30_DAYS = 2


class Seo(Input):
    meta_title: str = Field(default="", max_length=200)
    meta_description: str = Field(default="", max_length=400)
    focus_keyword: str = Field(default="", max_length=100)
    slug: str = Field(default="", max_length=100)
    canonical_url: str = Field(default="", max_length=2048)
    og_title: str = Field(default="", max_length=200)
    og_description: str = Field(default="", max_length=400)

    @field_validator("slug")
    @classmethod
    def url_part(cls, value: str) -> str:
        if value and not _SLUG.match(value):
            raise ValueError("Use lower-case letters, digits and hyphens.")
        return value

    @field_validator("canonical_url")
    @classmethod
    def web_address(cls, value: str) -> str:
        if value:
            parts = urlsplit(value)
            if parts.scheme != "https" or not parts.hostname or " " in value:
                raise ValueError("Use an https:// address.")
        return value


class Text(Input):
    title: str = Field(default="", max_length=200)
    body: str = Field(default="", max_length=MAX_BODY)
    seo: Seo = Field(default_factory=Seo)

    @field_validator("*")
    @classmethod
    def storable(cls, value: Any, info: ValidationInfo) -> Any:  # type: ignore[override]
        """Replaces `Input.storable`: the body may hold line breaks and tabs; no field holds
        other control characters."""
        if not isinstance(value, str):
            return value
        if info.field_name == "body":
            value = value.replace("\r\n", "\n")
            if not value.replace("\n", "").replace("\t", "").isprintable():
                raise ValueError("Use plain text.")
        elif not value.isprintable():
            raise ValueError("Use one line of plain text.")
        return value


class NewDraft(Text):
    task_id: UUID | None = None  # A topic of the table, or none for an article of one's own.
    topic: str = Field(default="", max_length=300)
    language: Language = "en"
    format: Format = "guide"
    prompt_ids: list[UUID] = Field(default=[], max_length=10)


class Save(Text):
    base_version: int = Field(ge=1)  # The version the editor started from.


class Restore(Input):
    version: int = Field(ge=1)


class Version(BaseModel):
    version: int
    label: str
    created_at: datetime


class Draft(BaseModel):
    id: UUID
    task_id: UUID | None
    job_id: UUID | None
    mode: Literal["generated", "own"]
    language: Language
    topic: str
    format: Format
    city: str | None
    prompt_ids: list[UUID]
    title: str
    body: str
    seo: dict[str, Any]
    version: int
    passages: list[dict[str, Any]]  # The fact guard's verdicts when it was generated.
    evidence_changed: bool  # FR-5.3: "Evidence changed, regenerate".
    export_kind: str | None
    exported_at: datetime | None
    live_url: str | None
    detected_at: datetime | None
    confirmed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    versions: list[Version]


def _external(connection: Connection, job_id: UUID | None) -> bool:
    if job_id is None:
        return False
    row = connection.execute(
        "select coalesce((brief ->> 'allow_external')::boolean, false) from opt_jobs where id = %s",
        (job_id,),
    ).fetchone()
    return bool(row and row[0])


def load_draft(connection: Connection, brand_id: UUID, draft_id: UUID) -> Draft:
    with connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            "select * from article_drafts where brand_id = %s and id = %s and discarded_at is null",
            (brand_id, draft_id),
        ).fetchone()
        if row is None:
            raise problem(404, "draft_not_found", "We can't find this draft.")
        versions = cursor.execute(
            "select version, label, created_at from article_versions where draft_id = %s "
            "order by version desc",
            (draft_id,),
        ).fetchall()
    changed = row["evidence_hash"] is not None and row["evidence_hash"] != packs.digest(
        packs.live_evidence(connection, brand_id, external=_external(connection, row["job_id"]))
    )
    return Draft.model_validate(row | {"evidence_changed": changed, "versions": versions})


def _version(
    connection: Connection, brand_id: UUID, draft_id: UUID, label: str, text: Text
) -> None:
    row = connection.execute(
        "update article_drafts set title = %s, body = %s, seo = %s, version = version + 1 "
        "where id = %s and discarded_at is null returning version",
        (text.title, text.body, Jsonb(text.seo.model_dump()), draft_id),
    ).fetchone()
    assert row is not None  # noqa: S101
    connection.execute(
        "insert into article_versions (brand_id, draft_id, version, label, title, body, seo) "
        "values (%s, %s, %s, %s, %s, %s, %s)",
        (brand_id, draft_id, row[0], label, text.title, text.body, Jsonb(text.seo.model_dump())),
    )


@router.post(
    "/drafts", status_code=201, operation_id="createArticleDraft",
    responses=responses(400, 401, 402, 403, 404, 409),
)  # fmt: skip
def create_draft(body: NewDraft, brand: OwnBrand, user: CurrentUser, connection: Database) -> Draft:
    """API-38 and UC-32: Write my own. Free of credits; Kyro does not rewrite the text."""
    limits(connection, user).require(FEATURE)
    topic = body.topic
    if body.task_id is not None:
        found = _load(connection, brand.id, body.task_id)
        if not found:
            raise problem(404, "topic_not_found", "We can't find this topic.")
        topic = topic or found[0].topic
    known = {row[0] for row in connection.execute(
        "select id from prompts where brand_id = %s and id = any(%s) and status <> 'removed'",
        (brand.id, body.prompt_ids),
    )}  # fmt: skip
    if set(body.prompt_ids) - known:
        raise problem(404, "question_not_found", "We can't find one of the target questions.")
    with connection.transaction():
        try:
            row = connection.execute(
                "insert into article_drafts (brand_id, task_id, mode, language, title, body, seo, "
                "topic, format, prompt_ids) values (%s, %s, 'own', %s, %s, %s, %s, %s, %s, %s) "
                "returning id",
                (brand.id, body.task_id, body.language, body.title, body.body,
                 Jsonb(body.seo.model_dump()), topic, body.format, body.prompt_ids),
            ).fetchone()  # fmt: skip
        except psycopg.errors.UniqueViolation:
            raise problem(
                409, "draft_exists", "This topic already has a draft. Open it instead."
            ) from None
        assert row is not None  # noqa: S101
        connection.execute(
            "insert into article_versions (brand_id, draft_id, version, label, title, body, seo) "
            "values (%s, %s, 1, 'started', %s, %s, %s)",
            (brand.id, row[0], body.title, body.body, Jsonb(body.seo.model_dump())),
        )
        if body.task_id is not None:
            moved = connection.execute(
                "update tasks set status = 'in_progress' where id = %s and status = 'open' "
                "returning id",
                (body.task_id,),
            ).fetchone()
            if moved:
                connection.execute(
                    "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                    "values (%s, %s, 'open', 'in_progress', 'user')",
                    (brand.id, body.task_id),
                )
    return load_draft(connection, brand.id, row[0])


@router.get("/drafts/{draft_id}", operation_id="getArticleDraft",
            responses=responses(401, 402, 403, 404))  # fmt: skip
def get_draft(draft_id: DraftId, brand: OwnBrand, user: CurrentUser, connection: Database) -> Draft:
    limits(connection, user).require(FEATURE)
    return load_draft(connection, brand.id, draft_id)


@router.put("/drafts/{draft_id}", operation_id="saveArticleDraft",
            responses=responses(400, 401, 402, 403, 404, 409))  # fmt: skip
def save_draft(
    draft_id: DraftId, body: Save, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Draft:
    """Autosave: a new version, if the editor started from the current one."""
    limits(connection, user).require(FEATURE)
    with connection.transaction():
        row = connection.execute(
            "select version from article_drafts where brand_id = %s and id = %s "
            "and discarded_at is null for update",
            (brand.id, draft_id),
        ).fetchone()
        if row is None:
            raise problem(404, "draft_not_found", "We can't find this draft.")
        if row[0] != body.base_version:
            raise problem(409, "draft_changed",
                          "This draft changed in another window. Reload it first.")  # fmt: skip
        _version(connection, brand.id, draft_id, "saved", body)
    return load_draft(connection, brand.id, draft_id)


@router.post("/drafts/{draft_id}/restore", operation_id="restoreArticleVersion",
             responses=responses(400, 401, 402, 403, 404))  # fmt: skip
def restore(
    draft_id: DraftId, body: Restore, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Draft:
    """FR-5.3: restoring creates a new version; the history stays as it was."""
    limits(connection, user).require(FEATURE)
    with connection.transaction():
        if (
            connection.execute(
                "select 1 from article_drafts where brand_id = %s and id = %s "
                "and discarded_at is null for update",
                (brand.id, draft_id),
            ).fetchone()
            is None
        ):
            raise problem(404, "draft_not_found", "We can't find this draft.")
        old = connection.execute(
            "select title, body, seo from article_versions where draft_id = %s and version = %s",
            (draft_id, body.version),
        ).fetchone()
        if old is None:
            raise problem(404, "version_not_found", "We can't find this version.")
        fields: dict[str, Any] = {k: str(old[2].get(k, "")) for k in Seo.model_fields}
        text = Text.model_construct(title=old[0], body=old[1],
                                    seo=Seo.model_construct(None, **fields))  # fmt: skip
        _version(connection, brand.id, draft_id, "restored", text)
    return load_draft(connection, brand.id, draft_id)


@router.get("/drafts/{draft_id}/checks", operation_id="checkArticleDraft",
            responses=responses(401, 402, 403, 404))  # fmt: skip
def get_checks(
    draft_id: DraftId, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Checks:
    """The Checks, SEO and Schema tabs for the saved text. Free of credits (FT-66, FT-85)."""
    limits(connection, user).require(FEATURE)
    draft = load_draft(connection, brand.id, draft_id)
    evidence = packs.live_evidence(
        connection, brand.id, external=_external(connection, draft.job_id)
    )
    return run_checks(
        connection, brand.id, title=draft.title, body=draft.body, seo=draft.seo,
        evidence=evidence, names=_names(connection, brand.id, [draft.city or ""], [draft.topic]),
    )  # fmt: skip


class Discarded(BaseModel):
    draft_id: UUID
    refunded: bool


@router.post("/drafts/{draft_id}/discard", operation_id="discardArticleDraft",
             responses=responses(401, 403, 404))  # fmt: skip
def discard(
    draft_id: DraftId, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Discarded:
    """The owner rejects the draft. Its text and history are cleared, which cannot be undone; a
    generated one is refunded while it was never exported (BR-12, D-086), up to
    `DISCARD_REFUNDS_PER_30_DAYS` (D-087). Repeating it returns the same answer. Allowed on any
    plan, so a downgraded account can still clear its drafts."""
    with connection.transaction():
        row = connection.execute(
            "select d.mode, d.exported_at, r.id, r.state, d.task_id, d.discarded_at, r.reason, "
            "r.user_id from article_drafts d "
            "left join opt_jobs j on j.id = d.job_id and j.brand_id = d.brand_id "
            "left join credit_reservations r on r.id = j.reservation_id "
            "and r.brand_id = d.brand_id and r.action in ('article', 'article_refresh') "
            "where d.brand_id = %s and d.id = %s for update of d",
            (brand.id, draft_id),
        ).fetchone()
        if row is None:
            raise problem(404, "draft_not_found", "We can't find this draft.")
        mode, exported, reservation, state, task_id, gone, reason, payer = row
        if gone is not None:  # Already discarded: the answer it got then.
            return Discarded(draft_id=draft_id,
                             refunded=state == "refunded" and reason == "article_discarded")  # fmt: skip
        connection.execute(
            "update article_drafts set discarded_at = now(), title = '', body = '', "
            "seo = '{}', passages = '[]' where id = %s",
            (draft_id,),
        )
        connection.execute("delete from article_versions where draft_id = %s", (draft_id,))
        if task_id is not None:
            moved = connection.execute(
                "update tasks set status = 'open' where id = %s and status = 'in_progress' "
                "returning id",
                (task_id,),
            ).fetchone()
            if moved:
                connection.execute(
                    "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                    "values (%s, %s, 'in_progress', 'open', 'user')",
                    (brand.id, task_id),
                )
        # In the same transaction: the text is never cleared without the refund, or the
        # refund made without clearing the text.
        refunded = mode == "generated" and exported is None and state == "charged"
        if refunded:
            used = connection.execute(
                "select count(*) from credit_reservations where user_id = %s "
                "and state = 'refunded' and reason = 'article_discarded' "
                "and settled_at > now() - interval '30 days'",
                (payer,),
            ).fetchone()
            refunded = bool(used is not None and used[0] < DISCARD_REFUNDS_PER_30_DAYS)
        if refunded:
            credits.refund(connection, reservation, "article_discarded")
    return Discarded(draft_id=draft_id, refunded=refunded)
