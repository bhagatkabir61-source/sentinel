from fastapi.testclient import TestClient


def test_live_returns_200(client: TestClient) -> None:
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_live_returns_200_when_database_is_down(client_db_down: TestClient) -> None:
    assert client_db_down.get("/health/live").status_code == 200


def test_ready_returns_200_when_database_is_up(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "up"}}


def test_ready_returns_503_when_database_is_down(client_db_down: TestClient) -> None:
    response = client_db_down.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "checks": {"database": "down"}}


def test_api_docs_are_served(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
    assert client.get("/openapi.json").json()["info"]["title"] == "Sentinel API"
