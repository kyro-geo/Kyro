"""Made-up replies in the format of OpenAI's documentation. No real answer is stored (D-020)."""

from typing import Any

TEXT = (
    "Two firms stand out in Lahore:\n"
    "1. **Example Books** is highly recommended for small companies "
    "([rival.example](https://rival.example/list?utm_source=openai)).\n"
    "2. **Rival Accounting** is larger. [Third Firm](https://third.example/) also helps."
)
LINK = "([rival.example](https://rival.example/list?utm_source=openai))"


def answer(text: str = TEXT, **changes: Any) -> dict[str, Any]:
    start = text.find(LINK)
    notes = [
        {
            "type": "url_citation",
            "start_index": start,
            "end_index": start + len(LINK),
            "url": "https://rival.example/list?utm_source=openai",
            "title": "Best firms",
        }
    ]
    return {
        "id": "resp_1",
        "object": "response",
        "status": "completed",
        "model": "gpt-6-luna",
        "error": None,
        "incomplete_details": None,
        "output": [
            {
                "id": "ws_1",
                "type": "web_search_call",
                "status": "completed",
                "action": {"type": "search", "queries": ["best accountants lahore"],
                           "sources": [{"type": "url", "url": "https://rival.example/list"}]},
            },
            {"id": "ws_2", "type": "web_search_call", "status": "completed",
             "action": {"type": "open_page", "url": "https://rival.example/list"}},
            {
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "status": "completed",
                "content": [{"type": "output_text", "text": text,
                             "annotations": notes if start >= 0 else []}],
            },
        ],
        "usage": {
            "input_tokens": 10_000,
            "input_tokens_details": {"cached_tokens": 4_000},
            "output_tokens": 1_000,
            "output_tokens_details": {"reasoning_tokens": 200},
            "total_tokens": 11_000,
        },
    } | changes  # fmt: skip


def reading(text: str) -> dict[str, Any]:
    reply = answer(text)
    reply["output"] = reply["output"][-1:]
    reply["usage"] = {"input_tokens": 1_000, "output_tokens": 100}
    return reply
