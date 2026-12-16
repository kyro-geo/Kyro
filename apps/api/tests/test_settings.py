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
