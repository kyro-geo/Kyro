import pytest
from kyro_api.settings import Settings
from pydantic import ValidationError


def test_local_defaults_need_no_configuration() -> None:
    assert Settings(_env_file=None).environment == "local"


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_other_environments_refuse_local_services(environment: str) -> None:
    with pytest.raises(ValidationError, match="must be set"):
        Settings(_env_file=None, environment=environment)


def test_secrets_are_not_printed() -> None:
    settings = Settings(_env_file=None, database_url="postgresql://u:hunter2@db/x")
    assert "hunter2" not in repr(settings)


def test_a_shared_login_secret_is_local_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://db.example/kyro")
    monkeypatch.setenv("REDIS_URL", "redis://redis.example")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "x" * 40)
    Settings(_env_file=None, environment="local")
    with pytest.raises(ValidationError, match="SUPABASE_JWT_SECRET"):
        Settings(_env_file=None, environment="staging")
