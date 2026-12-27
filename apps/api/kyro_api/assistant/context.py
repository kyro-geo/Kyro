"""What the assistant may know: the owner's own measured data, and nothing else (FR-8.6, D-120).

Each value is written the way the screens show it, because the assistant may only copy numbers. A
part that was not measured, or that the plan does not include, says so instead of being left out:
the assistant must be able to tell the owner that.
"""

import json
from collections.abc import Callable
from datetime import date
from typing import Any

import psycopg
from fastapi import HTTPException

from kyro_api.account import get_usage
from kyro_api.brands import Brand
from kyro_api.competitors import list_competitors
from kyro_api.entitlements import Entitlements
from kyro_api.improve.pack import _data
from kyro_api.improve.routes import fix_first, get_diagnostics
from kyro_api.offsite.progress import get_summary
from kyro_api.outcomes import get_results
from kyro_api.results import get_scores
from kyro_api.topic_gaps import get_topic_gaps
from kyro_api.visibility import get_visibility

Connection = psycopg.Connection[Any]
NOT_MEASURED = "not measured"
NOT_IN_PLAN = "not in this plan"
HIDDEN = "hidden: older than the history that this plan shows"  # D-139.
MOST_CHARS = 12_000
VERDICTS = {
    "helped": "Helped",
    "lower": "Lower",
    "unclear": "Unclear",
    "too_early": "Too early",
    "not_live": "Not live on the website yet",
}
CHANGES = {
    "up": "higher than the week before",
    "down": "lower than the week before",
    "within_noise": "within noise: no real change from the week before",
}


def _whole(value: float | None) -> int | str:
    return NOT_MEASURED if value is None else round(value)


def _day(value: date | None) -> str:
    return f"{value.day} {value:%B %Y}" if value else NOT_MEASURED


def _part(read: Callable[[], Any]) -> Any:
    """A part that the plan does not include says so. Any other refusal is a fault."""
    try:
        return read()
    except HTTPException as refusal:
        if refusal.status_code in (402, 403):
            return NOT_IN_PLAN
        raise


def build(
    connection: Connection, rights: Entitlements, brand: Brand, screen: str
) -> dict[str, Any]:
    user = rights.user_id

    def score() -> Any:
        if brand.results_hidden:
            return HIDDEN
        found = get_visibility(brand, user, connection)
        index = found.index
        return {
            "combined_visibility_index_of_100": _whole(index.value if index else None),
            "band_95_percent": f"{round(index.low)} to {round(index.high)}"
            if index
            else NOT_MEASURED,
            "week_starting": _day(index.week if index else None),
            "part_measured_in_ai_answers": _whole(found.measured),
            "part_website_readiness": _whole(found.readiness),
            "part_google_presence": _whole(found.google),
            "weekly_trend": CHANGES.get(found.change or "", "no earlier week to compare with"),
            "index_week_before": _whole(found.previous.value if found.previous else None),
        }

    def engines() -> Any:
        if brand.results_hidden:
            return HIDDEN
        rows = [
            {
                "engine": s.engine_name,
                "measured_score_of_100": _whole(s.measured),
                "band_95_percent": f"{round(s.low)} to {round(s.high)}"
                if s.low is not None and s.high is not None
                else NOT_MEASURED,
                "answers_counted": s.answers,
                "answers_that_named_the_business": s.mentions,
                "trend": CHANGES.get(s.change or "", "no earlier week to compare with"),
            }
            for s in get_scores(brand, user, connection)
        ]
        return rows or NOT_MEASURED

    def pages() -> dict[str, Any]:
        found = get_diagnostics(brand, user, connection)
        if found.state == "not_crawled":
            return {"pages_read": NOT_MEASURED, "pages_with_too_little_text": NOT_MEASURED}
        thin = [
            p.title or p.url
            for p in found.pages
            if any(c.id == "thin" and not c.passed for c in p.checks)
        ]
        return {
            "pages_read": found.pages_read,
            "pages_with_too_little_text": len(thin),
            "examples": [title[:120] for title in thin[:3]],
        }

    def tasks() -> Any:
        rows = [
            {"task": t.title[:200], "priority": t.priority, "why": [w[:200] for w in t.why[:2]]}
            for t in fix_first(brand, user, connection)
        ]
        return {"how_many_shown": len(rows), "tasks": rows} if rows else "no open task"

    def competitors() -> dict[str, Any]:
        found = list_competitors(brand, user, connection)
        return {
            "tracked": len(found.competitors),
            "plan_limit": "no limit" if found.limit is None else found.limit,
            "names": [(c.name or c.domain)[:80] for c in found.competitors[:5]],
        }

    def topic_gap() -> Any:
        found = get_topic_gaps(brand, user, connection)
        if found.state != "counted":
            return NOT_MEASURED
        if not found.gaps:
            return "no gap found"
        top = found.gaps[0]
        return {
            "topic": top.topic[:200],
            "covered_by": [name[:80] for name in top.competitors[:3]],
            "your_coverage": top.coverage,
        }

    def off_site() -> Any:
        if brand.results_hidden:
            return HIDDEN
        found = get_summary(brand, user, connection)
        return {
            "percent_done": "no action yet"
            if found.percent_done is None
            else f"{found.percent_done}%",
            "citation_gaps_open": found.gaps_open,
        }

    def changes() -> Any:
        found = get_results(brand, user, connection)
        if not found.changes:
            return "no change exported yet"
        return {
            "how_many_with_each_verdict": {VERDICTS[k]: n for k, n in found.counts.items()},
            "latest": [
                {"page": (c.title or c.url)[:120], "verdict": VERDICTS[c.verdict]}
                for c in found.changes[:5]
            ],
            "what_a_verdict_is": "mentions on changed pages compared with similar pages left "
            "alone; an observation, not proof of cause",
        }

    def usage() -> dict[str, Any]:
        found = get_usage(rights, connection)
        spots, asked = found.spot_checks, found.questions
        return {
            "plan": rights.plan.name,
            "ai_writing_credits_left": found.credits.left,
            "tracked_questions": f"{asked.used} of {asked.limit}"
            if asked.limit is not None
            else asked.used,
            "spot_checks_used_this_month": f"{spots.used} of {spots.limit}"
            if spots.limit is not None
            else spots.used,
            "month_ends_on": _day(found.cycle_end.date()),
            "measuring_uses_credits": "no",
        }

    return {
        "business": (brand.name or brand.domain)[:200],
        "screen_open_now": screen,
        "score": _part(score),
        "engines": _part(engines),
        "website_pages": _part(pages),
        "top_three_tasks": _part(tasks),
        "competitors": _part(competitors),
        "top_topic_gap": _part(topic_gap),
        "off_site_work": _part(off_site),
        "results_of_changes": _part(changes),
        "plan_and_usage": _part(usage),
    }


def render(context: dict[str, Any], earlier: list[str], question: str) -> str:
    """The context pack: every text in it is escaped data (SEC-9)."""
    facts = json.dumps(context, ensure_ascii=False, indent=1)
    if len(facts) > MOST_CHARS:
        raise ValueError("the assistant's context is larger than planned")
    parts = [f"<kyro_data>\n{_data(facts)}\n</kyro_data>"]
    parts += [f"<earlier_question>{_data(text)}</earlier_question>" for text in earlier]
    parts.append(f"<question>{_data(question)}</question>")
    return "\n".join(parts)
