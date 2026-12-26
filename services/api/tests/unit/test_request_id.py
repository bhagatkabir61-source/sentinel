import json

import pytest
from fastapi.testclient import TestClient


def _request_logs(output: str) -> list[dict[str, object]]:
    lines = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    return [line for line in lines if line.get("event") == "request"]


def test_generates_request_id(client: TestClient) -> None:
    response = client.get("/health/live")

    assert len(response.headers["X-Request-ID"]) == 32


def test_reuses_valid_incoming_request_id(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "trace-123"})

    assert response.headers["X-Request-ID"] == "trace-123"


def test_replaces_malformed_incoming_request_id(client: TestClient) -> None:
    response = client.get("/health/live", headers={"X-Request-ID": "bad id\twith spaces"})

    assert response.headers["X-Request-ID"] != "bad id\twith spaces"
    assert len(response.headers["X-Request-ID"]) == 32


def test_request_log_line_has_request_id(
    capsys: pytest.CaptureFixture[str], client: TestClient
) -> None:
    capsys.readouterr()

    response = client.get("/health/live")

    [log] = _request_logs(capsys.readouterr().out)
    assert log["request_id"] == response.headers["X-Request-ID"]
    assert log["path"] == "/health/live"
    assert log["status"] == 200
