"""The guard that keeps tools and tests off databases that are not on this computer."""

import pytest
from kyro_api.dbguard import OPT_IN, RemoteDatabaseError, database_hosts, require_local_database

HOSTED = "postgresql://postgres.abcd:secret@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"


@pytest.fixture(autouse=True)
def no_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(OPT_IN, raising=False)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://postgres:kyro-local-only@127.0.0.1:5432/postgres",
        "postgresql://postgres@localhost:5433/postgres",
        "postgresql://postgres@LOCALHOST/postgres",
        "postgresql://postgres@[::1]:5432/postgres",
        "postgresql://postgres@127.0.0.2/postgres",
        "host=127.0.0.1 port=5433 dbname=postgres user=postgres",
        "postgresql://postgres@localhost,127.0.0.1/postgres",
    ],
)
def test_local_databases_pass(url: str) -> None:
    require_local_database(url, purpose="a test")


@pytest.mark.parametrize(
    "url",
    [
        HOSTED,
        "postgresql://postgres@db.example.supabase.co:5432/postgres",
        "postgresql://postgres@10.0.0.5/postgres",
        "postgresql://postgres@192.168.1.10/postgres",
        "postgresql://postgres@localhost.example.com/postgres",
        "postgresql://postgres@127.0.0.1.nip.io/postgres",
        # One local host does not make a list of hosts local.
        "postgresql://postgres@localhost,db.example.com/postgres",
        # hostaddr wins over host in libpq, so a local name with a remote address is remote.
        "host=localhost hostaddr=203.0.113.7 dbname=postgres",
    ],
)
def test_remote_databases_are_refused(url: str) -> None:
    with pytest.raises(RemoteDatabaseError, match="not local"):
        require_local_database(url, purpose="a test")


@pytest.mark.parametrize(
    "url",
    [
        "not a connection string ===",
        "dbname=postgres user=postgres",  # no host: libpq would use PGHOST
        "postgresql:///postgres",
        "host=/var/run/postgresql dbname=postgres",
        "service=staging",
        "host=localhost passfile=/tmp/x dbname=postgres",
    ],
)
def test_addresses_the_guard_cannot_check_are_refused(url: str) -> None:
    with pytest.raises(RemoteDatabaseError):
        require_local_database(url, purpose="a test")


def test_the_error_never_shows_the_address() -> None:
    with pytest.raises(RemoteDatabaseError) as caught:
        require_local_database(HOSTED, purpose="a test")
    assert "secret" not in str(caught.value)
    assert "pooler" not in str(caught.value)


def test_the_opt_in_must_name_the_exact_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPT_IN, "true")
    with pytest.raises(RemoteDatabaseError):
        require_local_database(HOSTED, purpose="a test")
    monkeypatch.setenv(OPT_IN, "pooler.supabase.com")
    with pytest.raises(RemoteDatabaseError):
        require_local_database(HOSTED, purpose="a test")
    monkeypatch.setenv(OPT_IN, "AWS-0-eu-central-1.pooler.supabase.com")
    require_local_database(HOSTED, purpose="a test")


def test_the_opt_in_must_cover_every_remote_host(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPT_IN, "a.example.com")
    with pytest.raises(RemoteDatabaseError):
        require_local_database("postgresql://u@a.example.com,b.example.com/db", purpose="a test")


def test_tests_ignore_the_opt_in(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(OPT_IN, "aws-0-eu-central-1.pooler.supabase.com")
    with pytest.raises(RemoteDatabaseError) as caught:
        require_local_database(HOSTED, purpose="the database tests", opt_in=False)
    assert OPT_IN not in str(caught.value)


def test_hosts_lists_every_place_libpq_could_connect() -> None:
    assert database_hosts("host=a,b hostaddr=127.0.0.1,127.0.0.2") == [
        "a",
        "b",
        "127.0.0.1",
        "127.0.0.2",
    ]


@pytest.mark.parametrize("variable", ["PGSERVICE", "PGSERVICEFILE", "PGHOSTADDR"])
def test_libpq_variables_that_redirect_are_refused(
    monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    monkeypatch.setenv(variable, "203.0.113.7")
    with pytest.raises(RemoteDatabaseError, match=variable):
        require_local_database("postgresql://postgres@127.0.0.1/postgres", purpose="a test")


def test_a_uri_inside_dbname_is_not_a_host() -> None:
    # libpq does not expand it when psycopg connects, so the connection goes to localhost.
    assert database_hosts("dbname='postgresql://db.example.com/x' host=localhost") == ["localhost"]
