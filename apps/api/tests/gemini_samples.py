"""Made-up replies in the format of Google's Interactions API documentation, read on 18 December
2026. No real answer is stored (D-020)."""

from typing import Any

# "é" takes two bytes: Gemini's positions count bytes, so the note below starts later in bytes.
TEXT = "Café Books in Lahore is recommended. Rival Accounting is larger."
SUPPORTED = "Rival Accounting is larger."


def answer(text: str = TEXT, **changes: Any) -> dict[str, Any]:
    start = len(text[: text.find(SUPPORTED)].encode("utf-8")) if SUPPORTED in text else 0
    reply: dict[str, Any] = {
        "id": "int_1",
        "object": "interaction",
        "status": "completed",
        "model": "gemini-3.5-flash-lite",
        "created": "2026-12-18T10:00:00Z",
        "updated": "2026-12-18T10:00:04Z",
        "steps": [
            {
                "type": "google_search_call",
                "id": "call_1",
                "search_type": "web_search",
                "arguments": {"queries": ["best accountants lahore", "accountants lahore list"]},
            },
            {
                "type": "google_search_result",
                "call_id": "call_1",
                "result": [{"title": "Best firms", "url": "https://rival.example/list"}],
                "search_suggestions": '<style>.chip{}</style><div class="chip">accountants</div>',
            },
            {
                "type": "model_output",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://rival.example/list",
                                "title": "Best firms",
                                "start_index": start,
                                "end_index": start + len(SUPPORTED.encode("utf-8")),
                            }
                        ],
                    }
                ],
            },
        ],
        "usage": {
            "total_input_tokens": 1_000,
            "total_cached_tokens": 0,
            "total_output_tokens": 200,
            "total_tool_use_tokens": 3_000,
            "total_thought_tokens": 50,
            "total_tokens": 4_250,
            "grounding_tool_count": [{"type": "google_search", "count": 2}],
        },
    }
    return reply | changes
