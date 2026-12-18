"""Page diagnosis and task routing (FR-4.1, FR-4.10, Algorithms 8 and 9, BR-32, BR-35, BR-43).

Stages 1 to 4 of the optimizer: everything here reads stored pages and answers, calls no paid
service and uses no credits. Each finding carries a tier in the evidence order of BR-43:

1. eligibility (can an assistant read the page at all),
2. verified specifics (prices, timelines, figures),
3. an answer-first summary,
4. wording, last.

The limits below are design defaults to be calibrated on labelled pages (CLAUDE.md 3.5), kept
here so that one change moves every use. A priority is a ranking of the brand's own tasks, never
a promised gain (BR-27).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

import numpy as np

from kyro_api.crawler.embed import Vector
from kyro_api.crawler.extract import THIN_WORDS
from kyro_api.text import fold

DIAGNOSIS_VERSION = "2026-12-1"
# A passage at least this close to a question covers it: the limit readiness uses to call two
# questions the same (eval/relevance.py, W-05). Below it the page does not answer the question.
COVERS = 0.45
# Share of content tasks labelled High and, after them, Medium: tertiles (Algorithm 9).
HIGH_SHARE, MEDIUM_SHARE = 1 / 3, 2 / 3
# How much each open tier adds to a page's deficit, in the evidence order of BR-43.
TIER_WEIGHT = {2: 0.4, 3: 0.35, 4: 0.25}
MIN_DEFICIT = 0.1  # A page with no open flag can still lose a question.
LEAD_WORDS = (8, 80)  # An answer-first lead: one short paragraph (as readiness counts it).
MAX_WHY_PROMPTS = 3

Tier = Literal[1, 2, 3, 4]
Kind = Literal["technical", "structural", "rewrite", "content_gap"]
Priority = Literal["high", "medium", "low"]

# Words that say nothing an assistant can quote. Lower case, folded.
VAGUE = (
    "many companies", "many clients", "various services", "wide range of services",
    "all your needs", "best quality", "high quality services", "world class", "top notch",
    "one stop solution", "and much more", "call us to know more", "contact us to know more",
    "contact us for more", "second to none", "unmatched", "state of the art",
)  # fmt: skip
# A price, a duration, a percentage, a year or a count with its unit: something checkable.
_SPECIFIC = re.compile(
    r"(rs\.?\s?\d|pkr\s?\d|\$\s?\d|usd\s?\d|\d\s?%|\d+\s?(?:hours?|days?|weeks?|months?|years?"
    r"|minutes?|clients?|customers?|students?|patients?|projects?|branches|offices?)\b"
    r"|\b(?:19|20)\d{2}\b)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class PassageData:
    id: UUID
    heading_path: tuple[str, ...]
    text: str
    vector: Vector


@dataclass(frozen=True)
class PageData:
    id: UUID
    url: str
    title: str
    text: str
    http_status: int | None
    word_count: int
    flags: dict[str, Any]
    passages: Sequence[PassageData] = ()
    questions: Sequence[tuple[str, str]] = ()
    jsonld: Sequence[dict[str, Any]] = ()


@dataclass(frozen=True)
class Finding:
    id: str
    tier: Tier
    label: str  # What is checked, phrased so that "Pass" or "Flag" reads after it.
    passed: bool
    blocking: bool = False  # The page cannot be read: fix this before anything else.
    detail: str = ""


@dataclass(frozen=True)
class Coverage:
    """How well the page answers one question (Algorithm 8): best passage and its similarity,
    and the best competitor passage when competitors are tracked."""

    prompt_id: UUID
    similarity: float
    page_id: UUID | None
    passage_id: UUID | None
    competitor_similarity: float | None = None

    @property
    def covers(self) -> bool:
        return self.similarity >= COVERS

    @property
    def gap(self) -> float | None:
        if self.competitor_similarity is None:
            return None
        return self.competitor_similarity - self.similarity


@dataclass(frozen=True)
class LostPrompt:
    """A question where the latest answers of every engine left the brand out."""

    id: UUID
    text: str
    answers: int  # How many latest answers were read.
    named_instead: tuple[str, ...] = ()  # Tracked competitors that those answers named.


@dataclass
class PlannedTask:
    kind: Kind
    module: Literal["improve_pages", "blog_writer"]
    source: Literal["scan", "prompt"]
    title: str
    dedupe_key: str
    page_id: UUID | None = None
    target_url: str | None = None
    prompt_id: UUID | None = None
    passage_id: UUID | None = None
    why: list[str] = field(default_factory=list)
    score: float = 0.0
    priority: Priority = "medium"


def lead(page: PageData) -> PassageData | None:
    """The first passage under a heading, else the first passage."""
    return next((p for p in page.passages if p.heading_path), None) or next(
        iter(page.passages), None
    )


def answers_first(page: PageData) -> bool:
    first = lead(page)
    return first is not None and LEAD_WORDS[0] <= len(first.text.split()) <= LEAD_WORDS[1]


def vague_phrases(text: str) -> list[str]:
    folded = f" {fold(text)} "
    return [phrase for phrase in VAGUE if f" {phrase} " in folded]


def has_specifics(text: str) -> bool:
    return _SPECIFIC.search(text) is not None


def findings(page: PageData, site_blocked: bool = False) -> list[Finding]:
    """FR-4.10: every check of the Diagnostics tab, passed or not. Eligibility first."""
    flags = page.flags
    status = page.http_status
    out = [
        Finding(
            "reachable", 1, "Page answers without an error",
            status is None or status < 400, blocking=True,
            detail=f"The page answered with HTTP {status}." if status and status >= 400 else "",
        ),
        Finding(
            "javascript", 1, "Page readable without JavaScript",
            not flags.get("needs_javascript"), blocking=True,
            detail="Its text appears only after scripts run, and many assistants do not run "
            "them." if flags.get("needs_javascript") else "",
        ),
        Finding(
            "robots", 1, "Robots and meta allow crawling",
            not flags.get("noindex") and not site_blocked, blocking=True,
            detail=("The page asks search engines not to index it." if flags.get("noindex")
                    else "robots.txt keeps AI search robots away from the site."
                    if site_blocked else ""),
        ),
        Finding(
            "thin", 1, "Enough text to quote", page.word_count >= THIN_WORDS,
            detail=f"{page.word_count} words; pages under {THIN_WORDS} words are rarely quoted."
            if page.word_count < THIN_WORDS else "",
        ),
        Finding(
            "jsonld", 1, "Structured data is valid", not flags.get("invalid_jsonld"),
            detail="A JSON-LD block on the page cannot be read." if flags.get("invalid_jsonld")
            else "",
        ),
        Finding(
            "specifics", 2, "States prices, timelines or figures", has_specifics(page.text),
            detail="" if has_specifics(page.text) else
            "No price, timeline, year or count was found on the page.",
        ),
        Finding(
            "dates", 2, "Shows when it was published or updated", not flags.get("no_dates"),
            detail="No published or updated date was found." if flags.get("no_dates") else "",
        ),
        Finding(
            "answer_first", 3, "Starts with a short answer", answers_first(page),
            detail="" if answers_first(page) else
            "The page does not open with a short summary under its main heading.",
        ),
    ]  # fmt: skip
    vague = vague_phrases(page.text)
    out.append(
        Finding(
            "wording",
            4,
            "Uses specific wording",
            not vague,
            detail=f"Vague phrases: {', '.join(f'“{p}”' for p in vague[:3])}." if vague else "",
        )
    )
    return out


def coverages(
    pages: Sequence[PageData],
    prompts: Sequence[tuple[UUID, Vector]],
    competitor_vectors: Sequence[Vector] = (),
) -> dict[UUID, Coverage]:
    """Algorithm 8, lines 5 to 7: for each question, the brand's best passage on any page and
    the best competitor passage. Vectors are normalized, so a dot product is the cosine."""
    owned = [(page.id, passage) for page in pages for passage in page.passages]
    if not prompts:
        return {}
    wanted = np.array([vector for _, vector in prompts], dtype=np.float32)
    out: dict[UUID, Coverage] = {}
    own = wanted @ np.array([p.vector for _, p in owned], dtype=np.float32).T if owned else None
    rival = (
        (wanted @ np.array(competitor_vectors, dtype=np.float32).T).max(axis=1)
        if len(competitor_vectors) else None
    )  # fmt: skip
    for row, (prompt_id, _) in enumerate(prompts):
        best_similarity, page_id, passage_id = 0.0, None, None
        if own is not None:
            column = int(own[row].argmax())
            best_similarity = float(own[row, column])
            page_id, passage_id = owned[column][0], owned[column][1].id
        out[prompt_id] = Coverage(
            prompt_id, round(max(0.0, best_similarity), 4), page_id, passage_id,
            None if rival is None else round(float(rival[row]), 4),
        )  # fmt: skip
    return out


def deficit(found: Sequence[Finding]) -> float:
    """How much of the evidence order is still open on the page, from 0.1 to 1."""
    open_tiers = {f.tier for f in found if not f.passed and f.tier > 1}
    return max(MIN_DEFICIT, sum(TIER_WEIGHT[t] for t in open_tiers))


def _lost_line(prompt: LostPrompt) -> str:
    line = f"Not named in the latest {prompt.answers} AI answers for “{prompt.text}”."
    if prompt.named_instead:
        line += f" Named instead: {', '.join(prompt.named_instead[:3])}."
    return line


def plan(
    pages: Sequence[PageData],
    lost: Sequence[LostPrompt],
    covered: dict[UUID, Coverage],
    site_blocked: bool = False,
) -> list[PlannedTask]:
    """Algorithm 9. Technical fixes first (blocking ones High), then one content task per page
    that is the best match for questions the brand lost, then a Blog Writer task for each lost
    question that no page covers. Content tasks are labelled by tertile of deficit x relevance."""
    tasks: list[PlannedTask] = []
    found = {page.id: findings(page, site_blocked) for page in pages}
    for page in pages:
        for finding in found[page.id]:
            if finding.tier == 1 and not finding.passed:
                tasks.append(PlannedTask(
                    kind="technical", module="improve_pages", source="scan",
                    title=f"{finding.label}: {page.title or page.url}",
                    dedupe_key=f"fix:{page.id}:{finding.id}", page_id=page.id,
                    target_url=page.url, why=[finding.detail],
                    priority="high" if finding.blocking else "medium",
                ))  # fmt: skip

    by_page: dict[UUID, list[tuple[LostPrompt, Coverage]]] = {}
    for prompt in lost:
        best = covered.get(prompt.id)
        if best is None or best.page_id is None or not best.covers:
            tasks.append(PlannedTask(
                kind="content_gap", module="blog_writer", source="prompt",
                title=f"Cover a new topic: {prompt.text}", dedupe_key=f"prompt:{prompt.id}",
                prompt_id=prompt.id,
                why=[_lost_line(prompt), "No page on your site answers this question."],
                score=1.0,
            ))  # fmt: skip
            continue
        by_page.setdefault(best.page_id, []).append((prompt, best))

    content: list[PlannedTask] = []
    for page in pages:
        matches = sorted(by_page.get(page.id, []), key=lambda m: -m[1].similarity)
        if not matches:
            continue
        page_found = found[page.id]
        structural = not answers_first(page) or not page.questions
        top_prompt, top = matches[0]
        why = [_lost_line(prompt) for prompt, _ in matches[:MAX_WHY_PROMPTS]]
        why += [f.detail for f in page_found if not f.passed and f.tier > 1][:2]
        content.append(PlannedTask(
            kind="structural" if structural else "rewrite", module="improve_pages",
            source="prompt",
            title=f"{'Add an answer and FAQs to' if structural else 'Rewrite'} "
                  f"{page.title or page.url}",
            dedupe_key=f"page:{page.id}", page_id=page.id, target_url=page.url,
            prompt_id=top_prompt.id, passage_id=top.passage_id, why=why,
            score=round(deficit(page_found) * sum(c.similarity for _, c in matches), 4),
        ))  # fmt: skip
    _label(content)
    return tasks + sorted(content, key=lambda t: -t.score)


def _label(tasks: list[PlannedTask]) -> None:
    """Tertiles of the score: the top third High, the next Medium, the rest Low. A task without
    an evidence line is never above Medium (BR-35)."""
    ranked = sorted(tasks, key=lambda t: -t.score)
    total = len(ranked)
    for index, task in enumerate(ranked):
        task.priority = (
            "high" if index < total * HIGH_SHARE
            else "medium" if index < total * MEDIUM_SHARE else "low"
        )  # fmt: skip
        if not any(task.why) and task.priority == "high":
            task.priority = "medium"
