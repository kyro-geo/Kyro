"""What the writing model may use for one article, and nothing else (FR-5.2, FR-4.11, SEC-9,
D-086).

The brief's choices, the target questions and the brand's live evidence. Competitors' names are
left out on purpose: an article never names another business. Facts from outside the site
(source `external`) are included only when the owner allowed them in the brief. Every piece of
text is untrusted data: `render` puts each in its own delimited block with angle brackets
escaped, as the Improve Pages context pack does.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import psycopg

from kyro_api.improve.evidence import LIVE
from kyro_api.improve.pack import MAX_EVIDENCE, Evidence, _attr, _data

Connection = psycopg.Connection[Any]
LANGUAGE_NAMES = {"en": "English", "ur-Latn": "Roman Urdu", "ur": "Urdu (Urdu script)"}
FORMAT_NAMES = {"how_to": "how-to guide", "listicle": "list", "comparison": "comparison",
                "guide": "general guide"}  # fmt: skip


@dataclass(frozen=True)
class ArticlePack:
    brand: str
    category: str
    topic: str
    format: str
    language: str
    city: str | None
    prompts: list[str]
    evidence: list[Evidence] = field(default_factory=list)

    def render(self) -> str:
        parts = [
            f"<business name={_attr(self.brand)} category={_attr(self.category)}"
            f" city={_attr(self.city or '')}></business>",
            f"<brief format={_attr(FORMAT_NAMES[self.format])}"
            f" language={_attr(LANGUAGE_NAMES[self.language])}>{_data(self.topic)}</brief>",
        ]
        parts += [f'<question number="{n}">{_data(q)}</question>'
                  for n, q in enumerate(self.prompts, 1)]  # fmt: skip
        parts += [
            f"<evidence id={_attr(str(e.id))} source={_attr(e.source)}>{_data(e.text)}</evidence>"
            for e in self.evidence
        ]
        return "\n".join(parts)


def live_evidence(connection: Connection, brand_id: UUID, *, external: bool) -> list[Evidence]:
    """The facts an article may rely on: owner-provided first, then crawled, newest first."""
    rows = connection.execute(
        f"select id, source, text, url from evidence_items where brand_id = %s and {LIVE} "  # noqa: S608
        "and (%s or source <> 'external') "
        "order by source = 'crawled', created_at desc, id limit %s",
        (brand_id, external, MAX_EVIDENCE),
    ).fetchall()
    return [Evidence(r[0], r[1], r[2], r[3]) for r in rows]


def digest(evidence: Sequence[Evidence]) -> str:
    """Changes when a fact the article could use is added, edited or deleted (FR-5.3 banner)."""
    lines = sorted(f"{e.id}\t{e.text}" for e in evidence)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def build(
    connection: Connection,
    brand_id: UUID,
    *,
    topic: str,
    format: str,
    language: str,
    city: str | None,
    prompt_ids: Sequence[UUID],
    external: bool,
) -> ArticlePack:
    brand = connection.execute(
        "select coalesce(name, domain), coalesce(category, '') from brands where id = %s",
        (brand_id,),
    ).fetchone()
    if brand is None:
        raise LookupError("brand not found")
    prompts = [
        row[0]
        for row in connection.execute(
            "select text from prompts where brand_id = %s and id = any(%s) "
            "and status <> 'removed' order by array_position(%s, id)",
            (brand_id, list(prompt_ids), list(prompt_ids)),
        )
    ]
    return ArticlePack(
        brand=brand[0], category=brand[1], topic=topic, format=format, language=language,
        city=city, prompts=prompts,
        evidence=live_evidence(connection, brand_id, external=external),
    )  # fmt: skip
