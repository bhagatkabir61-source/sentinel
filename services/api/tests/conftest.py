from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from sentinel_api.main import create_app
from sentinel_common.config import Settings


async def database_up() -> None:
    return None


async def database_down() -> None:
    raise ConnectionError("connection refused")


@pytest.fixture
def settings() -> Settings:
    return Settings(  # type: ignore[call-arg]
        _env_file=None,
        env="test",
        log_level="INFO",
        log_format="json",
        database_url="postgresql://user:secret@localhost:5432/sentinel",
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings, check_database=database_up)) as test_client:
        yield test_client


@pytest.fixture
def client_db_down(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings, check_database=database_down)) as test_client:
        yield test_client
