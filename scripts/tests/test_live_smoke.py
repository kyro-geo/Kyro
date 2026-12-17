"""The nightly smoke test skips engines without a key and never calls anything here."""

import pytest
from live_smoke import main


def test_engines_without_a_key_are_skipped(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("OPENAI_API_KEY", "GEMINI_API_KEY", "PERPLEXITY_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(name, "")
    from kyro_api.settings import get_settings

    get_settings.cache_clear()
    try:
        assert main(["chatgpt", "gemini", "perplexity", "claude"]) == 0
    finally:
        get_settings.cache_clear()
    assert capsys.readouterr().out.splitlines() == [
        "chatgpt: skipped, no key",
        "gemini: skipped, no key",
        "perplexity: skipped, no key",
        "claude: skipped, no key",
    ]
