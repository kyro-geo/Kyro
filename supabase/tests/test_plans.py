"""Prices and limits are exactly those of CLAUDE.md, Section 11, and SRS Table 3.3."""

from typing import Any

import psycopg

Connection = psycopg.Connection[Any]


def test_prices(connection: Connection) -> None:
    prices = {
        (item, currency, period): amount / 100
        for item, currency, period, amount in connection.execute(
            "select coalesce(plan_id, add_on_id), currency, period, amount_minor from prices"
        )
    }
    assert prices == {
        ("free", "USD", "month"): 0,
        ("free", "PKR", "month"): 0,
        ("starter", "USD", "month"): 19,
        ("starter", "USD", "year"): 190,
        ("starter", "PKR", "month"): 3_999,
        ("starter", "PKR", "year"): 39_990,
        ("pro", "USD", "month"): 49,
        ("pro", "USD", "year"): 490,
        ("pro", "PKR", "month"): 9_999,
        ("pro", "PKR", "year"): 99_990,
        ("agency", "USD", "month"): 99,
        ("agency", "USD", "year"): 990,
        ("agency", "PKR", "month"): 20_999,
        ("agency", "PKR", "year"): 209_990,
        ("credits_10", "USD", "once"): 5,
        ("credits_10", "PKR", "once"): 1_400,
        ("questions_25", "USD", "month"): 15,
        ("questions_25", "PKR", "month"): 2_999,
    }


def test_limits(connection: Connection) -> None:
    order = ["free", "starter", "pro", "agency"]
    plans = {
        name: (limits, features, engines, trial_days, on_sale)
        for name, limits, features, engines, trial_days, on_sale in connection.execute(
            "select id, limits, features, engines, trial_days, on_sale from plans order by rank"
        )
    }
    assert list(plans) == order
    expected: dict[str, list[int | None]] = {
        "brands": [1, 1, 1, 5],
        "competitors_per_brand": [0, 2, 5, 5],
        "questions": [10, 15, 40, 75],
        "spot_checks_month": [0, 4, 8, 10],
        "pages_per_scan": [10, 50, 100, 100],
        "scans_per_brand_day": [5, 5, 5, 5],
        "refreshes_per_section_day": [2, 2, 2, 2],
        "credits_month": [0, 20, 60, 200],
        "offsite_drafts_month": [0, 30, 150, 500],
        "offsite_gaps_shown": [3, None, None, None],
        "keyword_rows": [0, 10, None, None],
        "history_days": [30, None, None, None],
        "history_months": [None, 6, None, None],
        # Q-005 defaults, not confirmed by the team.
        "page_builder_batch": [0, 0, 20, 50],
        "reddit_drafts_per_brand_day": [0, 5, 5, 5],
        "assistant_messages_day": [5, 20, 50, 100],
        "accuracy_judgments_per_brand_week": [50, 50, 50, 50],
        "first_runs_month": [10, 15, 40, 75],
    }
    for index, plan in enumerate(order):
        assert plans[plan][0] == {key: values[index] for key, values in expected.items()}
    assert len({frozenset(plans[plan][1]) for plan in order}) == 1, "every plan states each feature"
    first_plan = {
        "weekly_probing": "starter",
        "question_review": "starter",
        "google_data": "starter",
        "share_of_voice": "starter",
        "topic_gaps": "starter",
        "improve_fixes": "starter",
        "blog_writer": "starter",
        "export": "starter",
        "weekly_email": "starter",
        "pdf_report": "starter",
        "new_competitor_pages": "pro",
        "page_builder": "pro",
        "white_label": "agency",
    }
    for feature, first in first_plan.items():
        has = [plans[plan][1][feature] for plan in order]
        assert has == [order.index(plan) >= order.index(first) for plan in order], feature
    for feature, free in (
        ("ai_queries", "snapshot"),
        ("accuracy_check", "snapshot"),
        ("improve_diagnosis", "view"),
    ):
        assert [plans[plan][1][feature] for plan in order] == [free, "full", "full", "full"]
    three = ["chatgpt", "gemini", "perplexity"]
    assert [plans[plan][2] for plan in order] == [["gemini"], three, *[[*three, "claude"]] * 2]
    assert [plans[plan][3] for plan in order] == [0, 0, 0, 0]  # D-138: no trial
    assert not any(plans[plan][4] for plan in order), "nothing is sold yet (D-019, Q-007)"


def test_credit_costs_and_add_ons(connection: Connection) -> None:
    assert dict(connection.execute("select action, credits from credit_costs").fetchall()) == {
        "rewrite_section": 2,
        "article": 3,
        "article_refresh": 3,
        "page_builder_page": 2,
        "suggest_metadata": 1,
        "offsite_draft": 0,
        "faq": 2,  # Q-005
        "json_ld": 0,  # Q-005
    }
    assert connection.execute(
        "select id, grants, quantity, valid_months from add_ons order by id"
    ).fetchall() == [("credits_10", "credits", 10, 12), ("questions_25", "questions", 25, None)]
