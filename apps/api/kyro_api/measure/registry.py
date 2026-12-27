"""Which engines this installation can ask: an adapter, and a key for it (FR-2.6).

Whether an engine may be asked at all is the `enabled` column of its row, set only after its
terms are read (D-011, D-039). Whether a customer may use it is the entitlement service's call.
"""

from kyro_api.measure.claude import Claude
from kyro_api.measure.engines import ChatGPT, Engine
from kyro_api.measure.gemini import Gemini
from kyro_api.measure.openai import OpenAI
from kyro_api.measure.perplexity import Perplexity
from kyro_api.settings import Settings

ENGINES = ("chatgpt", "gemini", "perplexity", "claude")


def has_key(engine_id: str, settings: Settings) -> bool:
    key = {
        "chatgpt": settings.openai_api_key,
        "gemini": settings.gemini_api_key,
        "perplexity": settings.perplexity_api_key,
        "claude": settings.anthropic_api_key,
    }.get(engine_id)
    return bool(key and key.get_secret_value())


def build(engine_id: str, settings: Settings) -> Engine | None:
    """A new adapter, or None when this installation cannot ask that engine."""
    if not has_key(engine_id, settings):
        return None
    if engine_id == "chatgpt":
        return ChatGPT(OpenAI(settings.openai_api_key.get_secret_value()), settings.chatgpt_model)
    if engine_id == "gemini":
        return Gemini(settings.gemini_api_key.get_secret_value(), settings.gemini_model)
    if engine_id == "perplexity":
        key = settings.perplexity_api_key.get_secret_value()
        return Perplexity(key, settings.perplexity_model)
    if engine_id == "claude":
        return Claude(
            settings.anthropic_api_key.get_secret_value(),
            settings.claude_model,
            backup_key=settings.anthropic_api_key_2.get_secret_value(),
        )
    return None
