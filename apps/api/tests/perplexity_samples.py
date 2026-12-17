"""Made-up replies in the format of Perplexity's Agent API documentation, read on 18 December
2026. No real answer is stored (D-020)."""

from typing import Any

TEXT = "Example Books is often recommended [1]. Rival Accounting is larger [2][1]."


def answer(text: str = TEXT, **changes: Any) -> dict[str, Any]:
    reply: dict[str, Any] = {
        "id": "resp_1",
        "object": "response",
        "status": "completed",
        "model": "perplexity/sonar",
        "output": [
            {
                "type": "search_results",
                "results": [
                    {"id": 1, "url": "https://rival.example/list", "title": "Best  firms",
                     "snippet": "...", "date": "2026-11-01", "source": "web"},
                    {"id": 2, "url": "https://www.third.example/", "title": "Third",
                     "snippet": "...", "source": "web"},
                    {"id": 3, "url": "https://unused.example/", "title": "Unused", "source": "web"},
                ],
            },
            {
                "type": "message",
                "role": "assistant",
                "content": [{"type": "output_text", "text": text}],
            },
        ],
        "usage": {
            "input_tokens": 2_000,
            "output_tokens": 300,
            "total_tokens": 2_300,
            "input_tokens_details": {"cached_tokens": 0},
            "tool_calls_details": {"search_web": {"invocation": 1}},
            "cost": {"input_cost": 0.0005, "output_cost": 0.00075, "tool_calls_cost": 0.0025,
                     "total_cost": 0.00375, "currency": "USD"},
        },
    }  # fmt: skip
    return reply | changes
