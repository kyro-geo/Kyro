"""The weekly email (FR-8.2, UC-24, BR-10, BR-27, D-083).

Once a week per brand, after Monday 08:00 in the owner's time zone, a short email says what the
stored measurements show for the week that just ended:

- the Measured Score per engine with its 95% band, and whether it moved beyond noise;
- engines in the plan that have no score for the week, marked "not updated";
- the top three open fixes, the same list as the dashboard's Fix first;
- Share of Voice changes of the tracked competitors;
- sources cited for the first time, and sources no longer cited;
- verdicts reached in the week.

Every number is read from stored rows, so the email matches the dashboard. Nothing is projected;
"No visible change yet" is said when nothing moved. The email is queued in `email_log` (kind
`weekly`, ref `<brand>:<week>`) and sent by mail.deliver like billing emails. Every condition is
checked again when it is sent: the plan, the switch, a bounce or complaint, and the signing key.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
import structlog

from kyro_api.entitlements import load
from kyro_api.mail import NotYet
from kyro_api.measure.sov import Share, trend
from kyro_api.measure.stats import Band, overlaps
from kyro_api.notifications import unsubscribe_token
from kyro_api.settings import Settings
from kyro_api.text import printable

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

FEATURE = "weekly_email"
SEND_FROM = time(8, 0)  # Monday, local time.
WINDOW = timedelta(days=1)  # Not sent at all if it could not be queued by Tuesday 08:00.
VERDICTS = {
    "too_early": "Too early to tell",
    "helped": "Helped: higher than the pages you left unchanged, beyond the noise",
    "unclear": "Unclear",
    "lower": "Lower than the pages you left unchanged, beyond the noise",
    "no_visible_change": "No visible change yet",
    "higher_after": "Higher after you published (before and after only, no comparison group)",
    "lower_after": "Lower after you published (before and after only, no comparison group)",
}


def _zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except (ValueError, KeyError):
        return ZoneInfo("UTC")


def due_week(now: datetime, zone: str | None) -> date | None:
    """The ISO week to report on, or None outside Monday 08:00 to Tuesday 08:00 local time."""
    local = now.astimezone(_zone(zone))
    monday = local.date() - timedelta(days=local.weekday())
    opens = datetime.combine(monday, SEND_FROM, local.tzinfo)
    if not opens <= local < opens + WINDOW:
        return None
    return monday - timedelta(days=7)


def eligible(connection: Connection, user: UUID) -> bool:
    """The plan includes it, the switch is on, and the address is not known to bounce."""
    row = connection.execute(
        "select weekly_email, undeliverable from notification_preferences where user_id = %s",
        (user,),
    ).fetchone()
    if row is not None and (row[0] is False or row[1] is not None):
        return False
    try:
        return load(connection, user).allows(FEATURE)
    except LookupError:  # A deleted account.
        return False


def queue_weekly(connection: Connection, settings: Settings, *, now: datetime | None = None) -> int:
    """Hourly. Queues each active brand's email once per week (a unique key)."""
    if not settings.email_token_key.get_secret_value():
        return 0  # No unsubscribe link can be made: send nothing (D-083).
    now = now or datetime.now(UTC)
    rows = connection.execute(
        "select b.id, b.user_id, p.timezone from brands b join profiles p on p.id = b.user_id "
        "where b.status = 'active' and exists (select 1 from scores s where s.brand_id = b.id)"
    ).fetchall()
    queued = 0
    for brand, user, zone in rows:
        week = due_week(now, zone)
        if week is None:
            continue
        ref = f"{brand}:{week.isoformat()}"
        exists = connection.execute(
            "select 1 from email_log where user_id = %s and idempotency_key = %s",
            (user, f"weekly:{ref}"),
        ).fetchone()
        try:
            if exists or not eligible(connection, user):
                continue
        except psycopg.Error:  # One account's problem never stops the others.
            log.exception("weekly_email_queue_failed")
            continue
        done = connection.execute(
            "insert into email_log (user_id, kind, idempotency_key, ref) "
            "values (%s, 'weekly', %s, %s) on conflict (user_id, idempotency_key) do nothing",
            (user, f"weekly:{ref}", ref),
        )
        queued += done.rowcount
    return queued


@dataclass(frozen=True)
class EngineLine:
    name: str
    measured: Band | None  # None: not updated this week.
    previous: Band | None
    model_changed: bool

    def text(self) -> str:
        if self.measured is None:
            return f"- {self.name}: not updated this week (no complete weekly run)."
        now = self.measured
        line = f"- {self.name}: {_pct(now.value)} (95% band {_pct(now.low)} to {_pct(now.high)})."
        if self.previous is None:
            line += " No score the week before to compare with."
        elif overlaps(self.previous, now):
            line += f" Within noise of the previous week ({_pct(self.previous.value)})."
        else:
            moved = "Up" if now.value > self.previous.value else "Down"
            line += f" {moved} from {_pct(self.previous.value)}, beyond the noise."
        if self.model_changed:
            line += " The engine changed its model this week, which can move the score by itself."
        return line


def _pct(value: float) -> str:
    return f"{float(value):.0f}%"


def _engines(
    connection: Connection, brand: UUID, week: date, plan: tuple[str, ...]
) -> list[EngineLine]:
    rows = connection.execute(
        """
        select e.id, e.name,
          (select jsonb_build_object('m', s.measured, 'l', s.ci_low, 'h', s.ci_high,
                                     'model', s.model_id)
           from scores s where s.brand_id = %(brand)s and s.engine = e.id and s.week = %(week)s
             and s.measured is not null) as now,
          (select jsonb_build_object('m', o.measured, 'l', o.ci_low, 'h', o.ci_high,
                                     'model', o.model_id)
           from scores o where o.brand_id = %(brand)s and o.engine = e.id
             and o.week = %(week)s::date - 7 and o.measured is not null) as before
        from engines e where e.id = any(%(plan)s) order by array_position(%(plan)s, e.id)
        """,
        {"brand": brand, "week": week, "plan": list(plan)},
    ).fetchall()

    def band(found: dict[str, Any] | None) -> Band | None:
        return Band(float(found["m"]), float(found["l"]), float(found["h"])) if found else None

    def changed(now: dict[str, Any] | None, before: dict[str, Any] | None) -> bool:
        return bool(now and before and now["model"] and before["model"]
                    and now["model"] != before["model"])  # fmt: skip

    return [
        EngineLine(name, band(now), band(before), changed(now, before))
        for _, name, now, before in rows
    ]


def _fixes(connection: Connection, brand: UUID) -> list[str]:
    """The dashboard's Fix first: the three highest open tasks."""
    rows = connection.execute(
        "select title, priority from tasks where brand_id = %s and dismissed_at is null "
        "and module = any(%s) and status in ('open', 'in_progress') "
        "order by case priority when 'high' then 0 when 'medium' then 1 else 2 end, created_at, id "
        "limit 3",
        (brand, ["improve_pages", "blog_writer", "off_site"]),
    ).fetchall()
    return [f"{n}. {title} ({priority.capitalize()} priority)" for n, (title, priority) in
            enumerate(rows, 1)]  # fmt: skip


def _domains(connection: Connection, brand: UUID, week: date) -> set[str]:
    rows = connection.execute(
        "select distinct c.domain from citations c join probe_runs r on r.id = c.run_id "
        "where c.brand_id = %s and r.week = %s and r.run_no = 1 and r.spot_check_id is null",
        (brand, week),
    ).fetchall()
    return {domain for (domain,) in rows}


def _sources(connection: Connection, brand: UUID, week: date) -> list[str]:
    now = _domains(connection, brand, week)
    before = _domains(connection, brand, week - timedelta(days=7))
    if not before:
        return []  # Nothing to compare with yet.
    lines = []
    if added := sorted(now - before)[:5]:
        lines.append("Cited for the first time: " + ", ".join(added) + ".")
    if lost := sorted(before - now)[:5]:
        lines.append("No longer cited: " + ", ".join(lost) + ".")
    return lines


def _competitors(connection: Connection, brand: UUID, week: date) -> list[str]:
    """All engines together, the same panel both weeks (Algorithm 16)."""
    rows = connection.execute(
        """
        select s.competitor_id, coalesce(c.name, c.domain), s.week, s.k, s.n, s.questions
        from sov_snapshots s left join competitors c on c.id = s.competitor_id
        where s.brand_id = %(brand)s and s.engine is null and s.week in (%(week)s, %(before)s)
          and (s.competitor_id is null or c.status = 'active')
          and s.engines = (select o.engines from sov_snapshots o where o.brand_id = %(brand)s
                           and o.engine is null and o.competitor_id is null and o.week = %(week)s)
        """,
        {"brand": brand, "week": week, "before": week - timedelta(days=7)},
    ).fetchall()
    found: dict[tuple[UUID | None, date], Share] = {}
    names: dict[UUID | None, str] = {}
    for competitor, name, at, k, n, questions in rows:
        found[(competitor, at)] = Share(k, n, questions)
        names[competitor] = name or "Your brand"
    lines = []
    for competitor, name in sorted(names.items(), key=lambda item: (item[0] is not None, item[1])):
        now = found.get((competitor, week))
        if now is None:
            continue
        moved = trend([found.get((competitor, week - timedelta(days=7))), now])
        label = "You" if competitor is None else name
        line = f"- {label}: {_pct(100 * now.band.value)} share of voice"
        if moved.change == "within_noise":
            line += ", within noise of the previous week."
        elif moved.change in ("up", "down"):
            line += f", {moved.change} {abs(moved.change_points or 0)} points, beyond the noise."
        else:
            line += "."
        lines.append(line)
    return lines


def _verdicts(connection: Connection, brand: UUID, week: date) -> list[str]:
    rows = connection.execute(
        "select v.verdict, p.url from verdicts v join change_sets cs on cs.id = v.change_set_id "
        "left join pages p on p.id = cs.page_id where v.brand_id = %s and v.week = %s "
        "order by v.verdict, p.url",
        (brand, week),
    ).fetchall()
    return [f"- {url or 'A change you published'}: {VERDICTS.get(v, v)}." for v, url in rows]


def _unfinished(connection: Connection, brand: UUID, week: date, plan: tuple[str, ...]) -> bool:
    """Weekly first runs still waiting or retrying: the score may come in a little later."""
    return connection.execute(
        "select exists (select 1 from probe_runs where brand_id = %s and week = %s and run_no = 1 "
        "and spot_check_id is null and engine = any(%s) and status in ('queued', 'running'))",
        (brand, week, list(plan)),
    ).fetchone() == (True,)


def _plain(text: str) -> str:
    """A customer-written name, on one line and without control characters."""
    return " ".join("".join(c if printable(c) else " " for c in text).split())[:120]


def compose(
    connection: Connection, user: UUID, ref: str, settings: Settings,
    *, queued_at: datetime | None = None, now: datetime | None = None,
) -> tuple[str, str, dict[str, str]] | None:  # fmt: skip
    """Subject, text and headers, or None when it must not be sent (any condition failed).
    Raises mail.NotYet while the week's runs are unfinished, for up to WINDOW after queueing;
    after that the email goes out with those engines marked "not updated"."""
    key = settings.email_token_key.get_secret_value()
    brand_text, _, week_text = ref.partition(":")
    found = connection.execute(
        "select b.name, b.domain, p.timezone from brands b join profiles p on p.id = b.user_id "
        "where b.id::text = %s and b.user_id = %s and b.status = 'active'",
        (brand_text, user),
    ).fetchone()
    if not key or found is None or not eligible(connection, user):
        return None
    name, domain, _ = found
    brand, week = UUID(brand_text), date.fromisoformat(week_text)
    plan = load(connection, user).engines
    now = now or datetime.now(UTC)
    if _unfinished(connection, brand, week, plan) and (
        queued_at is None or now - queued_at < WINDOW
    ):
        raise NotYet
    engines = _engines(connection, brand, week, plan)
    if all(line.measured is None for line in engines):
        return None  # Nothing was measured that week: an email of blanks helps no one.
    title = _plain(name or "") or domain
    shown = week.strftime("%d %B %Y").lstrip("0")
    site = settings.site_url
    link = unsubscribe_token(key, user, "weekly_email")
    unsubscribe = f"{site}/unsubscribe?token={link}"
    one_click = f"{site}/unsubscribe/one-click?token={link}"
    compared = [line for line in engines if line.measured and line.previous]
    moved = any(
        not overlaps(line.previous, line.measured)  # type: ignore[arg-type]
        for line in compared
    )
    parts = [
        f"Your AI visibility for {title} ({domain}), week of {shown}.",
        "",
        "Measured Score: the share of answers to your questions that name you, per engine.",
        *[line.text() for line in engines],
    ]
    if compared and not moved:
        parts += ["", "No visible change yet: each score is within the noise of its previous week."]
    fixes = _fixes(connection, brand)
    parts += ["", "Fix first:", *(fixes or ["No open fixes right now."])]
    if rivals := _competitors(connection, brand, week):
        parts += ["", "Share of voice, all engines together:", *rivals]
    if sources := _sources(connection, brand, week):
        parts += ["", "Sources the engines cited:", *sources]
    if verdicts := _verdicts(connection, brand, week):
        parts += ["", "Results of your changes:", *verdicts]
    parts += [
        "",
        f"Open your dashboard: {site}/dashboard?brand={brand}",
        "",
        "Scores come from the official engine APIs, which can differ from the consumer apps. "
        "Kyro shows what was measured and promises no ranking or traffic.",
        "",
        "--",
        "You get this because the weekly email is on for your Kyro account.",
        f"Unsubscribe in one click: {unsubscribe}",
        f"Email settings: {site}/settings?tab=notifications",
    ]
    headers = {
        "List-Unsubscribe": f"<{one_click}>",
        "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
    }
    return f"Kyro weekly: {title}, week of {shown}", "\n".join(parts) + "\n", headers
