"""Export stored answers for labelling, and the system's own readings to compare with.

Writes, from the database in DATABASE_URL:

- `eval/work/parse_to_label.jsonl`: answers to label by hand (question, answer, brand names). It
  holds customers' answers, so `eval/work/` is never committed.
- `eval/predictions/parse.jsonl`: what the parser stored for the same answers (IDs and readings
  only, no text).
- `eval/labels/repeatability.jsonl`: pairs of answers to one question on one engine in one week.
  Measured pairs, not labels by hand; `planned` is false for a re-run after a flip (D-044).

A database that is not local needs ALLOW_REMOTE_DATABASE_HOST set to its host for this one
command (kyro_api/dbguard.py). Calls no provider.
Usage: uv run python eval/export_answers.py [--limit 100]
"""

import argparse
import json
from pathlib import Path
from typing import Any

import psycopg
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.settings import get_settings
from pydantic import ValidationError

HERE = Path(__file__).parent

ANSWERS = """
select r.id::text, p.text as question, r.engine, r.raw ->> 'names_text' as answer,
       b.name, b.aliases, b.domain,
       own.id is not null as mentioned, own.rank, coalesce(own.sentiment, 'absent') as sentiment
from probe_runs r
join prompts p on p.id = r.prompt_id
join brands b on b.id = r.brand_id
left join mentions own on own.run_id = r.id and own.is_own
where r.parsed_at is not null and r.spot_check_id is null
order by r.answered_at desc
limit %s
"""

PAIRS = """
select a.prompt_id::text, a.engine, a.week::text,
       exists (select from mentions m where m.run_id = a.id and m.is_own),
       exists (select from mentions m where m.run_id = b.id and m.is_own),
       b.spot_check_id is not null
from probe_runs a
join probe_runs b on b.prompt_id = a.prompt_id and b.engine = a.engine and b.week = a.week
  and b.id <> a.id and (b.run_no > a.run_no or b.spot_check_id is not null)
where a.run_no = 1 and a.spot_check_id is null
  and a.parsed_at is not null and b.parsed_at is not null
"""


def write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), "utf-8")
    print(f"{len(rows)} rows: {path}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100)
    limit = parser.parse_args().limit
    try:
        url = get_settings().database_url.get_secret_value()
        require_local_database(url, purpose="export_answers")
    except (RemoteDatabaseError, ValidationError) as error:
        raise SystemExit(str(error)) from error
    with psycopg.connect(url) as connection:
        answers = connection.execute(ANSWERS, (limit,)).fetchall()
        pairs = connection.execute(PAIRS).fetchall()
    write(
        HERE / "work" / "parse_to_label.jsonl",
        [
            {
                "id": run_id,
                "question": question,
                "engine": engine,
                "answer": answer,
                "brand": {"name": name, "aliases": aliases, "domain": domain},
                "labeller": "",
                "label": {"mentioned": None, "rank": None, "sentiment": None},
            }
            for run_id, question, engine, answer, name, aliases, domain, *_ in answers
        ],
    )
    write(
        HERE / "predictions" / "parse.jsonl",
        [
            {"id": row[0], "predicted": {"mentioned": row[7], "rank": row[8], "sentiment": row[9]}}
            for row in answers
        ],
    )
    write(
        HERE / "labels" / "repeatability.jsonl",
        [
            {
                "question_id": prompt,
                "engine": engine,
                "week": week,
                "first": first,
                "second": second,
                "planned": spot_check,
            }
            for prompt, engine, week, first, second, spot_check in pairs
        ],
    )


if __name__ == "__main__":
    main()
