"""Settings shared by the API and the worker, read from the environment or a local `.env` file."""

import os
from decimal import Decimal
from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from kyro_api.dbguard import RemoteDatabaseError, require_local_database, require_local_redis

LOCAL_DATABASE_URL = "postgresql://postgres:kyro-local-only@127.0.0.1:5432/postgres"
LOCAL_REDIS_URL = "redis://127.0.0.1:6379/0"
# The service names of infra/docker-compose.yml: local to the Compose network. They are trusted
# only inside it (KYRO_IN_COMPOSE, set there), since outside a DNS search suffix could resolve them.
COMPOSE_DATABASE_HOSTS = frozenset({"db"})
COMPOSE_REDIS_HOSTS = frozenset({"redis"})
IN_COMPOSE = "KYRO_IN_COMPOSE"


class Settings(BaseSettings):
    # Secrets are SecretStr, so printing or logging the settings never reveals them.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    environment: Literal["local", "staging", "production"] = "local"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: SecretStr = SecretStr(LOCAL_DATABASE_URL)
    redis_url: SecretStr = SecretStr(LOCAL_REDIS_URL)

    # Who signs the login tokens: the project's public keys (hosted), or a shared secret (local).
    supabase_url: str = ""
    supabase_jwt_secret: SecretStr = SecretStr("")

    # Without a key ChatGPT is not asked.
    openai_api_key: SecretStr = SecretStr("")
    chatgpt_model: str = "gpt-6-luna"
    # D-111: the model that reads the answers and checks their claims. A "claude-" model uses
    # ANTHROPIC_API_KEY, any other OPENAI_API_KEY. Without that key no question is asked and nothing
    # is shown as measured.
    parser_model: str = "claude-haiku-5-5"
    # D-041: grounded with Google Search. Without a key Gemini is not asked.
    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = "gemini-3.5-flash-lite"
    # D-042: Perplexity's Agent API. Without a key Perplexity is not asked.
    perplexity_api_key: SecretStr = SecretStr("")
    perplexity_model: str = "perplexity/sonar"
    # D-043: Claude with Anthropic's web search tool. Without a key Claude is not asked.
    anthropic_api_key: SecretStr = SecretStr("")
    # D-112: optional. Used for every Claude call when Anthropic refuses the first key.
    anthropic_api_key_2: SecretStr = SecretStr("")
    claude_model: str = "claude-haiku-5-5"
    # D-061: the model that writes Improve Pages edits, with the same key. Without a key no
    # rewrite can start, and no credit is reserved.
    writer_model: str = "claude-sonnet-5-5"
    # D-120, D-143: the in-app assistant, through OpenRouter. Short answers from given data, many a
    # day: the small model. Without a key the assistant is off.
    openrouter_api_key: SecretStr = SecretStr("")
    assistant_model: str = "anthropic/claude-haiku-5.5"
    # D-052: read-only GA4 and Search Console. Without all three, Google cannot be connected.
    # The redirect URI registered with Google is SITE_URL + /settings/google/callback.
    site_url: str = "http://localhost:3000"
    google_data_client_id: str = ""
    google_data_client_secret: SecretStr = SecretStr("")
    # "id:key,id:key" from scripts/new_token_key.py; the first encrypts. Never in the database.
    google_token_keys: SecretStr = SecretStr("")
    # D-065: the GitHub App (contents and pull requests only). Without all five, pull requests are
    # off and export is text or a file. Its setup URL is SITE_URL + /settings/github/callback,
    # with "Request user authorization (OAuth) during installation" switched on.
    github_app_id: str = ""
    github_app_slug: str = ""
    github_app_private_key: SecretStr = SecretStr("")
    github_app_client_id: str = ""
    github_app_client_secret: SecretStr = SecretStr("")
    # The first import reads this many days; later ones re-read the last few, which Google revises.
    google_backfill_days: int = Field(default=90, ge=1, le=480)
    google_reread_days: int = Field(default=5, ge=1, le=30)
    google_most_rows: int = Field(default=100_000, ge=1_000)
    # GA4 sessions from these sources count as AI visits, besides GA4's "AI Assistant" channel.
    ai_referrer_domains: tuple[str, ...] = (
        "chatgpt.com", "chat.openai.com", "openai.com", "perplexity.ai", "gemini.google.com",
        "bard.google.com", "claude.ai", "copilot.microsoft.com", "deepseek.com", "grok.com",
        "x.ai", "meta.ai", "you.com", "phind.com", "poe.com", "mistral.ai",
    )  # fmt: skip
    # D-074: Stripe for USD. Test mode only: a live key is refused unless BILLING_LIVE_MODE is
    # true, and that needs a legal entity first (Q-004). STRIPE_PRICE_IDS maps "starter:month",
    # "credits_10:once" and so on to Stripe Price IDs (docs/runbooks/billing-setup.md); amounts
    # come only from the prices table.
    billing_live_mode: bool = False
    # FR-10.20: off until the team confirms deleting old history (Q-018); the job then only counts.
    retention_delete_enabled: bool = False
    stripe_secret_key: SecretStr = SecretStr("")
    stripe_webhook_secret: SecretStr = SecretStr("")
    stripe_price_ids: dict[str, str] = {}
    stripe_api_version: str = "2026-12-16.endive"
    stripe_tax_enabled: bool = False
    # D-075: Safepay for PKR, unverified until a sandbox payment is checked (Q-017).
    safepay_enabled: bool = False
    safepay_api_key: SecretStr = SecretStr("")
    safepay_secret_key: SecretStr = SecretStr("")
    safepay_webhook_secret: SecretStr = SecretStr("")
    # D-079: billing emails through Resend. With no key, emails stay queued and nothing is sent.
    # EMAIL_FROM must be an address on the team's verified sending domain (Q-019).
    resend_api_key: SecretStr = SecretStr("")
    email_from: str = ""
    # D-083: signs one-click unsubscribe links (any long random string; changing it voids old
    # links). Without it no weekly email is queued, because it could not be unsubscribed from.
    email_token_key: SecretStr = SecretStr("")
    # D-083: Resend's webhook signing secret ("whsec_..."), for bounces and complaints.
    resend_webhook_secret: SecretStr = SecretStr("")
    # D-113: Cloudflare Turnstile before a free scan. Empty: the published test key when local, and
    # refused everywhere else (human_check.py). D-133: outside local the check itself is off until
    # human_check_enabled is true. The web app reads the same variable for sign-up.
    human_check_enabled: bool = False
    turnstile_secret_key: SecretStr = SecretStr("")
    # The API's public address, which the payment providers return to and call.
    api_url: str = "http://localhost:8000"
    # D-094: keyword estimates (FR-3.6, FR-3.7). Paid providers that the team has not approved yet
    # (Q-023), so both are off by default and nothing calls them until a flag and a key are set.
    dataforseo_enabled: bool = False
    dataforseo_login: str = ""
    dataforseo_password: SecretStr = SecretStr("")
    dataforseo_rows: int = Field(default=100, ge=1, le=1000)  # Rows a request; each row is paid.
    serper_enabled: bool = False
    serper_api_key: SecretStr = SecretStr("")
    # US dollars for one Serper credit: the dearest pack on serper.dev on 23 December 2026, so the
    # logged cost is never below the real one. Replace it with the pack the team buys.
    serper_usd_per_credit: Decimal = Field(default=Decimal("0.001"), ge=0)
    # Page Builder quality checks (FR-6.7, Algorithm 13), calibrated by evaluation 9 (D-102).
    # Similarity compares the text that changes per page ("variable") or whole pages ("page").
    page_builder_similarity_max: float = Field(default=0.85, gt=0, le=1)
    page_builder_unique_share_min: float = Field(default=0.18, ge=0, lt=1)
    page_builder_facts_min: int = Field(default=3, ge=1, le=10)
    page_builder_similarity_on: Literal["variable", "page"] = "variable"
    # BR-30. Every paid call is refused once either cap is reached. Days are in UTC.
    spend_cap_total_usd: Decimal = Field(default=Decimal("1"), ge=0)
    spend_cap_user_usd: Decimal = Field(default=Decimal("0.5"), ge=0)

    @model_validator(mode="after")
    def require_real_services_outside_local(self) -> Self:
        if self.environment == "local":
            # D-105: a hosted address in a developer's .env must not be used by a local API or
            # worker. The opt-in variables are read from the process environment only.
            in_compose = os.environ.get(IN_COMPOSE) == "1"
            try:
                require_local_database(
                    self.database_url.get_secret_value(),
                    purpose="Kyro with ENVIRONMENT=local",
                    also_local=COMPOSE_DATABASE_HOSTS if in_compose else frozenset(),
                )
                require_local_redis(
                    self.redis_url.get_secret_value(),
                    purpose="Kyro with ENVIRONMENT=local",
                    also_local=COMPOSE_REDIS_HOSTS if in_compose else frozenset(),
                )
            except RemoteDatabaseError as error:
                raise ValueError(str(error)) from None
        else:
            for name, default in (
                ("database_url", LOCAL_DATABASE_URL),
                ("redis_url", LOCAL_REDIS_URL),
            ):
                if getattr(self, name).get_secret_value() == default:
                    raise ValueError(f"{name.upper()} must be set when ENVIRONMENT is not local")
            if self.supabase_jwt_secret.get_secret_value():
                raise ValueError("SUPABASE_JWT_SECRET is for local use; hosted projects sign keys")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
