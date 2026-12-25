"""The Combined Visibility Index (FR-2.3, BR-1, Algorithm 5, D-044, D-115): only stored parts, a
missing part is named, and two weeks are compared only when they are made of the same parts."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb
from seed import insert
from test_brands_api import code, create, login

Connection = psycopg.Connection[Any]
WEEK = date(2026, 12, 14)
BEFORE = WEEK - timedelta(weeks=1)


class Site:
    def __init__(self, api: TestClient, db: Connection) -> None:
        self.api, self.db, self.headers = api, db, login(db)
        self.brand = UUID(create(api, self.headers)["id"])
        self.prompt = insert(
            db,
            "prompts",
            brand_id=self.brand,
            text="Who?",
            normalized_text=str(uuid4()),
            is_branded=False,
            source="user",
        )

    def score(
        self, engine: str, measured: float, low: float, high: float, week: date = WEEK,
    ) -> None:  # fmt: skip
        """A scored week with the answer behind it."""
        now = datetime.now(UTC)
        answer = {"parsed_at": now, "answered_at": now, "answer_text": "A", "model_id": "m",
                  "parser_version": "v"}  # fmt: skip
        insert(self.db, "probe_runs", brand_id=self.brand, prompt_id=self.prompt, engine=engine,
               week=week, run_no=1, status="succeeded", **answer)  # fmt: skip
        insert(self.db, "scores", brand_id=self.brand, engine=engine, week=week, measured=measured,
               ci_low=low, ci_high=high, runs=10, mentions=1, model_id="m",
               config_version="v")  # fmt: skip

    def ready(self, score: float, at: datetime) -> None:
        crawl = insert(
            self.db, "crawls", brand_id=self.brand, trigger="manual", page_limit=10, status="failed"
        )
        insert(self.db, "readiness_reports", brand_id=self.brand, crawl_id=crawl, score=score,
               band="good", checks=Jsonb([]), rubric_version="v", computed_at=at)  # fmt: skip

    def get(self) -> dict[str, Any]:
        response = self.api.get(f"/api/brands/{self.brand}/visibility", headers=self.headers)
        assert response.status_code == 200, response.text
        body: dict[str, Any] = response.json()
        return body


@pytest.fixture
def site(api: TestClient, db: Connection) -> Site:
    return Site(api, db)


def test_nothing_measured_gives_no_index(site: Site) -> None:
    body = site.get()
    assert (body["index"], body["measured"], body["missing"]) == (
        None,
        None,
        ["readiness", "google"],
    )
    site.ready(70, datetime(2026, 12, 15, tzinfo=UTC))
    body = site.get()
    assert (body["index"], body["readiness"], body["missing"]) == (None, 70, ["google"])


def test_the_index_is_the_formula_over_the_parts_that_exist(site: Site) -> None:
    site.score("gemini", 40, 20, 60)
    site.score("chatgpt", 60, 40, 80)
    # Without readiness: the measured part alone.
    body = site.get()
    assert (body["index"]["value"], body["missing"]) == (50, ["readiness", "google"])
    site.ready(70, datetime(2026, 12, 15, tzinfo=UTC))
    body = site.get()
    # (0.50 x 50 + 0.35 x 70) / 0.85, and the ends of the band with 30 and 70.
    assert body["index"] == {"week": "2026-12-14", "value": 58.24, "low": 46.47, "high": 70.0}
    assert (body["measured"], body["google"], body["missing"]) == (50, None, ["google"])
    assert body["weights"] == {"measured": 0.5, "readiness": 0.35, "google": 0.15}
    assert sorted(body["engines"]) == ["ChatGPT", "Gemini"]
    assert (body["left_out"], body["previous"], body["change"]) == ([], None, None)


def test_an_engine_without_this_weeks_score_is_left_out_by_name(site: Site) -> None:
    site.score("gemini", 40, 20, 60)
    site.score("chatgpt", 90, 80, 95, week=BEFORE)  # Down this week: last week's is not mixed in.
    body = site.get()
    assert (body["measured"], body["engines"], body["left_out"]) == (40, ["Gemini"], ["ChatGPT"])


@pytest.mark.parametrize(
    ("last", "change"),
    [((40, 20, 60), "within_noise"), ((5, 0, 10), "up"), ((99, 98, 100), "down")],
)
def test_a_change_needs_bands_that_do_not_overlap(
    site: Site, last: tuple[float, float, float], change: str
) -> None:
    site.score("gemini", 50, 40, 60)
    site.score("gemini", *last, week=BEFORE)
    site.ready(70, datetime(2026, 12, 8, tzinfo=UTC))
    body = site.get()
    assert (body["previous"]["week"], body["change"]) == ("2026-12-07", change)


def test_weeks_made_of_other_parts_are_not_compared(site: Site) -> None:
    site.score("gemini", 50, 40, 60)
    site.score("gemini", 5, 0, 10, week=BEFORE)
    site.ready(70, datetime(2026, 12, 15, tzinfo=UTC))  # No check existed the week before.
    assert (site.get()["previous"], site.get()["change"]) == (None, None)
    site.ready(60, datetime(2026, 12, 9, tzinfo=UTC))
    assert site.get()["change"] == "up"
    site.score("chatgpt", 50, 40, 60)  # Not scored the week before.
    assert (site.get()["previous"], site.get()["change"]) == (None, None)


def test_another_account_sees_nothing(site: Site, db: Connection) -> None:
    path = f"/api/brands/{site.brand}/visibility"
    assert code(site.api.get(path, headers=login(db))) == (404, "brand_not_found")
