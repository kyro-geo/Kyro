"""Accuracy Check (FR-2.13, Algorithm 7): what the answers state as fact about the business,
judged against its own website.

A model proposes; the text decides. A claim whose quotation is not in the answer is dropped, and a
verdict whose quotation is not in the passage it names becomes "unverifiable". Without a passage
to compare with, a claim is unverifiable and no model is asked. Judgments are automated (BR-26)
and limited per brand and week.
"""

import json
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from importlib.resources import files
from typing import Any, Literal
from uuid import UUID, uuid4, uuid5

import psycopg
import structlog
from fastapi import HTTPException
from pydantic import BaseModel, Field, ValidationError

from kyro_api.crawler.embed import Embedder
from kyro_api.entitlements import load
from kyro_api.measure.openai import OpenAI, ProviderError, Usage, highest_cost, output_text
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from kyro_api.text import fold

log = structlog.get_logger()
Connection = psycopg.Connection[Any]

EXTRACT_VERSION = "extract_claims.v1"
JUDGE_VERSION = "judge_claim.v1"
_PROMPTS = files(__package__).joinpath("prompts")
EXTRACT = _PROMPTS.joinpath(f"{EXTRACT_VERSION}.txt").read_text("utf-8")
JUDGE = _PROMPTS.joinpath(f"{JUDGE_VERSION}.txt").read_text("utf-8")
METRIC = "accuracy_judgments_per_brand_week"
MAX_OUTPUT_TOKENS = 1_500
MAX_CLAIMS = 5
PASSAGES = 3
MAX_ANSWER_CHARACTERS = 40_000

Verdict = Literal["supported", "contradicted", "unverifiable"]


class Claim(BaseModel):
    type: Literal["price", "service", "location", "hours", "contact", "other"]
    claim: str = Field(max_length=500)
    quote: str = Field(max_length=1_000)


class Claims(BaseModel):
    claims: list[Claim]


class Judgment(BaseModel):
    verdict: Verdict
    passage: int
    quote: str = Field(max_length=1_000)


def _schema(model: type[BaseModel]) -> dict[str, Any]:
    schema = model.model_json_schema()

    def strict(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                node["additionalProperties"] = False
                node["required"] = list(node.get("properties", {}))
            node.pop("maxLength", None)
            if isinstance(node.get("title"), str):  # A label; a field named "title" is a dict.
                del node["title"]
            for value in node.values():
                strict(value)
        elif isinstance(node, list):
            for value in node:
                strict(value)

    strict(schema)
    return schema


def _data(text: str) -> str:
    """The text cannot close its own tag."""
    return text.replace("<", "\u2039").replace(">", "\u203a")


MIN_QUOTE_WORDS = 3


def _contains(text: str, quote: str) -> bool:
    """The quotation stands in the text as whole words, and is long enough to show something: a
    word such as "a" or "5" is in almost any text (independent review of D-050)."""
    folded = fold(quote)
    return len(folded.split()) >= MIN_QUOTE_WORDS and f" {folded} " in f" {fold(text)} "


class Checker:
    provider = "openai"

    def __init__(self, client: OpenAI, model: str) -> None:
        self._client = client
        self.model = model

    @property
    def highest_cost(self) -> Decimal:
        return highest_cost(self.model, searches=0, max_output_tokens=MAX_OUTPUT_TOKENS)

    def _ask(self, instructions: str, data: str, name: str, model: type[BaseModel]) -> Any:
        reply = self._client.respond(
            {
                "model": self.model,
                "instructions": instructions,
                "input": data,
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": name,
                        "strict": True,
                        "schema": _schema(model),
                    }
                },
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "reasoning": {"effort": "low"},
                "store": False,
            }
        )
        text, _ = output_text(reply.raw)
        try:
            return model.model_validate(json.loads(text)), reply.usage
        except (ValueError, ValidationError):
            raise ProviderError(f"{name}_invalid", retry=False, usage=reply.usage) from None

    def extract(self, question: str, answer: str, name: str, aliases: str) -> tuple[Claims, Usage]:
        return self._ask(  # type: ignore[no-any-return]
            EXTRACT.format(name=name, aliases=aliases or "no other name"),
            f"<question>\n{_data(question)}\n</question>\n"
            f"<answer>\n{_data(answer[:MAX_ANSWER_CHARACTERS])}\n</answer>",
            "claims",
            Claims,
        )

    def judge(self, claim: str, passages: Sequence[str]) -> tuple[Judgment, Usage]:
        numbered = "\n".join(
            f'<passage number="{n}">\n{_data(text)}\n</passage>'
            for n, text in enumerate(passages, start=1)
        )
        return self._ask(  # type: ignore[no-any-return]
            JUDGE, f"<claim>\n{_data(claim)}\n</claim>\n{numbered}", "judgment", Judgment
        )


def kept(claims: Claims, answer: str) -> list[Claim]:
    """Claims whose quotation is in the answer, one per wording, at most MAX_CLAIMS."""
    seen: set[str] = set()
    out = []
    for claim in claims.claims:
        key = fold(claim.claim)
        if key and key not in seen and _contains(answer, claim.quote):
            seen.add(key)
            out.append(claim)
    return out[:MAX_CLAIMS]


def decided(judgment: Judgment, passages: Sequence[str]) -> tuple[Verdict, int | None, str | None]:
    """Algorithm 7, step 4: a verdict stands only with a quotation found in the passage it names."""
    if judgment.verdict == "unverifiable" or not 1 <= judgment.passage <= len(passages):
        return "unverifiable", None, None
    if not _contains(passages[judgment.passage - 1], judgment.quote):
        return "unverifiable", None, None
    return judgment.verdict, judgment.passage - 1, judgment.quote


@dataclass(frozen=True)
class _Run:
    brand_id: UUID
    user_id: UUID
    question: str
    answer: str
    name: str
    aliases: str


def check(
    connection: Connection, run_id: UUID, checker: Checker, embed: Embedder, guard: SpendGuard
) -> int:
    """Extracts the claims of one read answer that names the business, once, then judges those not
    judged yet, within the brand's weekly allowance. Returns how many were judged. Safe to run
    again. `connection` must be in autocommit mode."""
    run = _load(connection, run_id)
    if run is None:
        return 0
    # One worker per brand at a time: the claims waiting are the brand's, so two answers checked
    # together would pay twice for the same claim (independent review of D-050). It waits rather
    # than skips, so the second answer's claims are still read.
    key = (str(uuid5(run.brand_id, "accuracy")),)
    connection.execute("select pg_advisory_lock(hashtextextended(%s, 0))", key)
    try:
        return _check(connection, run, run_id, checker, embed, guard)
    finally:
        connection.execute("select pg_advisory_unlock(hashtextextended(%s, 0))", key)


def _check(
    connection: Connection,
    run: _Run,
    run_id: UUID,
    checker: Checker,
    embed: Embedder,
    guard: SpendGuard,
) -> int:
    payer = Payer(run.user_id, run.brand_id)
    try:
        if not connection.execute("select from claims where run_id = %s", (run_id,)).fetchone():
            found, _ = guard.paid(
                lambda: checker.extract(run.question, run.answer, run.name, run.aliases),
                usage_of=lambda result: result[1],
                payer=payer,
                purpose="accuracy_extract",
                provider=checker.provider,
                model=checker.model,
                highest_cost=checker.highest_cost,
            )
            for claim in kept(found, run.answer):
                connection.execute(
                    "insert into claims (brand_id, run_id, claim_text, type) "
                    "values (%s, %s, %s, %s) on conflict (run_id, claim_text) do nothing",
                    (run.brand_id, run_id, claim.claim, claim.type),
                )
        return _judge_all(connection, run, run_id, checker, embed, guard, payer)
    except (ProviderError, SpendCapReachedError) as error:
        code = error.code if isinstance(error, ProviderError) else f"spend_cap_{error.scope}"
        log.warning("accuracy_check_stopped", error_code=code)
        return 0


def _judge_all(
    connection: Connection,
    run: _Run,
    run_id: UUID,
    checker: Checker,
    embed: Embedder,
    guard: SpendGuard,
    payer: Payer,
) -> int:
    # The brand's claims not judged yet, from this answer or earlier ones that were stopped by the
    # weekly limit or a provider error.
    pending = connection.execute(
        """
        select c.id, c.claim_text from claims c join probe_runs r on r.id = c.run_id
        where c.brand_id = %s and c.verdict is null and r.week > current_date - 28
        order by c.run_id = %s desc, c.claim_text
        """,
        (run.brand_id, run_id),
    ).fetchall()
    if not pending:
        return 0
    rights = load(connection, run.user_id)
    judged = 0
    for claim_id, text in pending:
        (vector,) = embed([text])
        evidence = connection.execute(
            """
            select s.id, s.text from passages s join pages p on p.id = s.page_id
            where s.brand_id = %s and p.competitor_id is null and p.gone_at is null
              and s.removed_at is null and s.embedding is not null
            order by s.embedding <=> %s::extensions.vector limit %s
            """,
            (run.brand_id, str(vector), PASSAGES),
        ).fetchall()
        if not evidence:
            # Nothing of the site to compare with: unverifiable, and no model is asked.
            _save(connection, claim_id, "unverifiable", None, None, None)
            judged += 1
            continue
        # A released allowance needs a new key, so each attempt has its own.
        key = f"accuracy:{claim_id}:{uuid4()}"
        with connection.transaction():
            try:
                rights.use(connection, METRIC, key=key, scope=str(run.brand_id))
            except HTTPException:  # The allowance is used up for this week.
                log.info("accuracy_allowance_used", brand_id=str(run.brand_id))
                return judged
        passages: list[str] = [row[1] for row in evidence]

        def ask(claim: str = text, found: list[str] = passages) -> tuple[Judgment, Usage]:
            return checker.judge(claim, found)

        try:
            judgment, _ = guard.paid(
                ask,
                usage_of=lambda result: result[1],
                payer=payer,
                purpose="accuracy_judge",
                provider=checker.provider,
                model=checker.model,
                highest_cost=checker.highest_cost,
            )
        except BaseException:
            # Not judged, so it does not count; the next check of the brand tries again.
            connection.execute(
                "select private.release_allowance(%s, %s, %s)",
                (run.user_id, METRIC, key),
            )
            raise
        verdict, index, quote = decided(judgment, passages)
        passage = evidence[index][0] if index is not None else None
        _save(connection, claim_id, verdict, passage, quote, checker.model)
        judged += 1
    return judged


def _save(
    connection: Connection,
    claim_id: UUID,
    verdict: Verdict,
    passage: UUID | None,
    quote: str | None,
    model: str | None,
) -> None:
    connection.execute(
        "update claims set verdict = %s, evidence_passage_id = %s, evidence_quote = %s, "
        "judge_model_id = %s, judged_at = now() where id = %s",
        (verdict, passage, quote, model, claim_id),
    )


def _load(connection: Connection, run_id: UUID) -> _Run | None:
    """Only a read answer that names the business: there is nothing to check in the others."""
    row = connection.execute(
        """
        select r.brand_id, b.user_id, p.text, coalesce(r.answer_text, sa.answer_text), b.name,
               array_to_string(b.aliases, ', ')
        from probe_runs r join brands b on b.id = r.brand_id join prompts p on p.id = r.prompt_id
        left join shared_answers sa on sa.id = r.shared_answer_id
        where r.id = %s and r.status = 'succeeded' and r.parsed_at is not null
          -- Weekly first answers only: re-runs and spot-checks repeat a question already read.
          and r.run_no = 1 and r.spot_check_id is null
          and b.archived_at is null and b.name is not null
          and exists (select from mentions m where m.run_id = r.id and m.is_own)
        """,
        (run_id,),
    ).fetchone()
    if row is None or not row[3]:
        return None
    return _Run(row[0], row[1], row[2], row[3], row[4], row[5] or "")
