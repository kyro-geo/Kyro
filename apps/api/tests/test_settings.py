from pathlib import Path

import pytest
from kyro_api.dbguard import OPT_IN, REDIS_OPT_IN
from kyro_api.settings import IN_COMPOSE, Settings
from pydantic import ValidationError

HOSTED_DB = "postgresql://postgres.abcd:secret@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"
HOSTED_REDIS = "rediss://default:secret@eu1-example.upstash.io:6379"


@pytest.fixture(autouse=True)
def no_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPT_IN, raising=False)
    monkeypatch.delenv(REDIS_OPT_IN, raising=False)
    monkeypatch.delenv(IN_COMPOSE, raising=False)


def test_local_defaults_need_no_configuration() -> None:
    assert Settings(_env_file=None).environment == "local"


@pytest.mark.parametrize("environment", ["staging", "production"])
def test_other_environments_refuse_local_services(environment: str) -> None:
    with pytest.raises(ValidationError, match="must be set"):
        Settings(_env_file=None, environment=environment)


def test_secrets_are_not_printed() -> None:
    settings = Settings(_env_file=None, database_url="postgresql://u:hunter2@127.0.0.1/x")
    assert "hunter2" not in repr(settings)
    # Nor does the error that refuses a remote database.
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, database_url=HOSTED_DB)
    assert "secret" not in str(error.value)
    assert "supabase.com" not in str(error.value)


def test_a_shared_login_secret_is_local_only(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://db.example/kyro")
    monkeypatch.setenv("REDIS_URL", "redis://redis.example")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "x" * 40)
    Settings(
        _env_file=None,
        environment="local",
        database_url="postgresql://postgres@127.0.0.1/kyro",
        redis_url="redis://127.0.0.1:6379/0",
    )
    with pytest.raises(ValidationError, match="SUPABASE_JWT_SECRET"):
        Settings(_env_file=None, environment="staging")


@pytest.mark.parametrize(
    ("database_url", "redis_url"),
    [
        ("postgresql://postgres:pw@127.0.0.1:5432/postgres", "redis://127.0.0.1:6379/0"),
        ("postgresql://postgres@localhost/postgres", "redis://localhost:6379/0"),
    ],
)
def test_local_services_load(database_url: str, redis_url: str) -> None:
    Settings(_env_file=None, database_url=database_url, redis_url=redis_url)


def test_compose_names_are_local_only_inside_compose(monkeypatch: pytest.MonkeyPatch) -> None:
    compose = {"database_url": "postgresql://postgres:pw@db:5432/postgres"}
    with pytest.raises(ValidationError, match="not local"):
        Settings(_env_file=None, **compose)
    with pytest.raises(ValidationError, match="Redis"):
        Settings(_env_file=None, redis_url="redis://redis:6379/0")
    monkeypatch.setenv(IN_COMPOSE, "1")
    Settings(_env_file=None, **compose, redis_url="redis://redis:6379/0")


@pytest.mark.parametrize(
    "database_url",
    [
        HOSTED_DB,
        "postgresql://postgres@db.example.supabase.co:5432/postgres",
        "postgresql://postgres@10.0.0.5/postgres",
        "postgresql://postgres@db.internal/postgres",
        "host=localhost hostaddr=203.0.113.7 dbname=postgres",
        "dbname=postgres user=postgres",
        "not a connection string ===",
    ],
)
def test_a_local_environment_refuses_a_remote_database(database_url: str) -> None:
    with pytest.raises(ValidationError, match=r"not local|cannot be read|names no host"):
        Settings(_env_file=None, database_url=database_url)


@pytest.mark.parametrize(
    "redis_url",
    [
        HOSTED_REDIS,
        "redis://10.0.0.5:6379/0",
        "redis://redis.example.com:6379/0",
        "sentinel://localhost:26379",
        "redis:///0",
        # kombu reads these as failover lists.
        "redis://127.0.0.1:6379/0;redis://evil.example.com:6379/0",
        "redis://127.0.0.1:6379/0,redis://evil.example.com:6379/0",
    ],
)
def test_a_local_environment_refuses_a_remote_redis(redis_url: str) -> None:
    with pytest.raises(ValidationError, match="Redis"):
        Settings(_env_file=None, redis_url=redis_url)


def test_the_opt_in_names_one_exact_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPT_IN, "true")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=HOSTED_DB)
    monkeypatch.setenv(OPT_IN, "aws-0-eu-central-1.pooler.supabase.com")
    Settings(_env_file=None, database_url=HOSTED_DB)
    monkeypatch.setenv(REDIS_OPT_IN, "upstash.io")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=HOSTED_DB, redis_url=HOSTED_REDIS)
    monkeypatch.setenv(REDIS_OPT_IN, "eu1-example.upstash.io")
    Settings(_env_file=None, database_url=HOSTED_DB, redis_url=HOSTED_REDIS)


def test_the_opt_in_is_not_read_from_the_env_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = tmp_path / ".env"
    env.write_text(f"DATABASE_URL={HOSTED_DB}\n{OPT_IN}=aws-0-eu-central-1.pooler.supabase.com\n")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValidationError, match="not local"):
        Settings()


def test_hosted_environments_are_not_held_to_local_hosts() -> None:
    Settings(_env_file=None, environment="staging", database_url=HOSTED_DB, redis_url=HOSTED_REDIS)
