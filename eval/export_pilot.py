"""Export the rows for evaluations 10 (cost) and 12 (time to first value) from the database.

Writes to `eval/work/` (never committed), with accounts and brands replaced by a hash of their ID:

- `accounts.jsonl`: each account's current plan, currency, billing period and price.
- `llm_calls.jsonl`: every logged external call of the last `--days` days, with its exact model,
  purpose, status and cost.
- `first_value.jsonl`: when each brand's URL was entered, and when its first readiness score and
  first measured snapshot were stored.

Then run `uv run python eval/harness.py costs ttfv`. Reads only; calls no provider. A database
that is not local needs ALLOW_REMOTE_DATABASE_HOST set to its host for this one command
(kyro_api/dbguard.py), for example on the main database during the pilot (docs/runbooks/pilot.md).

Usage: uv run python eval/export_pilot.py [--days 30]
"""

import argparse
import json
from pathlib import Path
from typing import Any

import psycopg
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.settings import get_settings
from pydantic import ValidationError

WORK = Path(__file__).parent / "work"
# Each ID is replaced by encode(sha256(convert_to(id::text, 'UTF8')), 'hex').
ACCOUNTS = """
select encode(sha256(convert_to(p.id::text, 'UTF8')), 'hex') as account,
       case when s.status = 'trialing' then 'trial' else coalesce(s.plan_id, 'free') end as plan,
       s.currency, s.period, pr.amount_minor as price_minor
from profiles p
left join lateral (
  select * from subscriptions s
  where s.user_id = p.id and s.status in ('trialing', 'active', 'past_due')
  order by s.created_at desc limit 1
) s on true
left join prices pr
  on pr.plan_id = s.plan_id and pr.currency = s.currency and pr.period = s.period
"""

CALLS = """
select encode(sha256(convert_to(user_id::text, 'UTF8')), 'hex') as account,  -- null stays null
       provider, model_id, purpose, status, cost_usd::text, (created_at at time zone 'UTC')::date
from llm_calls
where created_at >= now() - make_interval(days => %s)
"""

FIRST_VALUE = """
select encode(sha256(convert_to(b.id::text, 'UTF8')), 'hex') as brand, b.created_at as url_at,
       (select min(r.computed_at) from readiness_reports r where r.brand_id = b.id),
       (select min(s.computed_at) from scores s where s.brand_id = b.id and s.measured is not null),
       now()
from brands b
"""


def write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, default=str) + "\n" for row in rows), "utf-8")
    print(f"{len(rows)} rows: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30)
    days = parser.parse_args().days
    try:
        url = get_settings().database_url.get_secret_value()
        require_local_database(url, purpose="export_pilot")
    except (RemoteDatabaseError, ValidationError) as error:
        raise SystemExit(str(error)) from error
    with psycopg.connect(url) as connection:
        accounts = connection.execute(ACCOUNTS).fetchall()
        calls = connection.execute(CALLS, (days,)).fetchall()
        first = connection.execute(FIRST_VALUE).fetchall()
    keys = ("account", "plan", "currency", "period", "price_minor")
    write(WORK / "accounts.jsonl", [dict(zip(keys, row, strict=True)) for row in accounts])
    keys = ("account", "provider", "model_id", "purpose", "status", "cost_usd", "day")
    write(WORK / "llm_calls.jsonl", [dict(zip(keys, row, strict=True)) for row in calls])
    keys = ("brand", "url_at", "readiness_at", "snapshot_at", "observed_until")
    write(WORK / "first_value.jsonl", [dict(zip(keys, row, strict=True)) for row in first])


if __name__ == "__main__":
    main()
