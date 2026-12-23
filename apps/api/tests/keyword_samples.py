"""Replies in the providers' documented formats, for contract tests (D-094). They are written from
the documentation and serper.dev's sample replies, not recorded from a paid call: no key exists
yet (Q-023). The domains and keywords are made up."""

from typing import Any


def ranked_reply(items: list[dict[str, Any]] | None = None, **changes: Any) -> dict[str, Any]:
    items = items if items is not None else [
        ranked_item("tax consultant lahore", 1900, "commercial", 3, "https://rival.example/tax"),
        ranked_item("ntn registration", 5400, "informational", 7, "https://rival.example/ntn"),
        ranked_item("accountant near me", None, "local", 12, "https://rival.example/"),
    ]  # fmt: skip
    task = {
        "id": "12231204-0000-0000-0000-000000000000", "status_code": 20000,
        "status_message": "Ok.", "cost": 0.01236,
        "result": [{"target": "rival.example", "location_code": 2586, "language_code": "en",
                    "total_count": len(items), "items_count": len(items), "items": items}],
    }  # fmt: skip
    reply = {"version": "0.1.20261201", "status_code": 20000, "status_message": "Ok.",
             "cost": 0.01236, "tasks_count": 1, "tasks_error": 0, "tasks": [task]}  # fmt: skip
    return reply | changes


def ranked_item(
    keyword: str, volume: int | None, intent: str, position: int, url: str
) -> dict[str, Any]:
    return {
        "se_type": "google",
        "keyword_data": {
            "keyword": keyword, "location_code": 2586, "language_code": "en",
            "keyword_info": {"search_volume": volume, "competition": 0.4, "cpc": 0.5},
            "search_intent_info": {"se_type": "google", "main_intent": intent,
                                   "foreign_intent": None},
        },
        "ranked_serp_element": {
            "se_type": "google",
            "serp_item": {"type": "organic", "rank_group": position, "rank_absolute": position + 1,
                          "domain": "rival.example", "title": keyword.title(), "url": url},
        },
    }  # fmt: skip


def serper_reply(links: list[str] | None = None, **changes: Any) -> dict[str, Any]:
    links = links if links is not None else [
        "https://www.rival.example/tax", "https://directory.example/lahore/accountants",
        "https://shop.example.com/services",
    ]  # fmt: skip
    organic = [
        {"title": f"Result {n}", "link": link, "snippet": "…", "position": n}
        for n, link in enumerate(links, start=1)
    ]
    return {"searchParameters": {"q": "tax consultant lahore", "gl": "pk", "hl": "en",
                                 "type": "search", "engine": "google"},
            "organic": organic, "credits": 1} | changes  # fmt: skip
