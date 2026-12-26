import pytest
from pydantic import ValidationError

from sentinel_common.config import Settings

DB_URL = "postgresql://user:secret@localhost:5432/sentinel"


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SENTINEL_ENV", "SENTINEL_LOG_LEVEL", "SENTINEL_LOG_FORMAT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("SENTINEL_DATABASE_URL", DB_URL)


def test_reads_sentinel_env_vars(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTINEL_ENV", "docker")
    monkeypatch.setenv("SENTINEL_LOG_LEVEL", "debug")
    monkeypatch.setenv("SENTINEL_LOG_FORMAT", "json")

    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert settings.env == "docker"
    assert settings.log_level == "DEBUG"
    assert settings.log_format == "json"
    assert str(settings.database_url) == DB_URL


def test_defaults() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert (settings.env, settings.log_level, settings.log_format) == ("local", "INFO", "console")


def test_invalid_log_level_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTINEL_LOG_LEVEL", "LOUD")

    with pytest.raises(ValidationError, match="log_level"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_missing_database_url_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SENTINEL_DATABASE_URL")

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_non_postgres_url_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SENTINEL_DATABASE_URL", "mysql://user:pw@host/db")

    with pytest.raises(ValidationError, match="database_url"):
        Settings(_env_file=None)  # type: ignore[call-arg]


def test_repr_hides_database_password() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]

    assert "secret" not in repr(settings)
