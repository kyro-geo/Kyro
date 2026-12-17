"""Made-up replies in the format of Anthropic's web search tool documentation, read on 18 December
2026. No real answer is stored (D-020)."""

from typing import Any


def answer(**changes: Any) -> dict[str, Any]:
    reply: dict[str, Any] = {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "stop_reason": "end_turn",
        "content": [
            {"type": "thinking", "thinking": "", "signature": "x"},
            {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search",
             "input": {"query": "best accountants lahore"}},
            {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_1", "content": [
                {"type": "web_search_result", "url": "https://rival.example/list",
                 "title": "Best firms", "page_age": "April 30, 2026", "encrypted_content": "e"},
            ]},
            {"type": "text", "text": "Two firms stand out. "},
            {"type": "text", "text": "Rival Accounting is the largest.", "citations": [
                {"type": "web_search_result_location", "url": "https://rival.example/list",
                 "title": "Best firms", "encrypted_index": "i",
                 "cited_text": "Rival Accounting is the largest firm"},
            ]},
            {"type": "text", "text": " Example Books also helps."},
        ],
        "usage": {
            "input_tokens": 5_000,
            "cache_read_input_tokens": 0,
            "cache_creation_input_tokens": 0,
            "output_tokens": 400,
            "server_tool_use": {"web_search_requests": 1},
        },
    }  # fmt: skip
    return reply | changes
