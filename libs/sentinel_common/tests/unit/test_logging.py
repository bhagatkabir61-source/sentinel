import json
import logging

import pytest
import structlog

from sentinel_common.logging import configure_logging


def test_json_lines_include_bound_context(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", "json")
    structlog.contextvars.bind_contextvars(request_id="abc123")
    try:
        structlog.get_logger("test").info("hello", answer=42)
    finally:
        structlog.contextvars.clear_contextvars()

    line = json.loads(capsys.readouterr().out.strip())
    assert line["event"] == "hello"
    assert line["answer"] == 42
    assert line["request_id"] == "abc123"
    assert line["level"] == "info"
    assert "timestamp" in line


def test_stdlib_logs_are_json_too(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO", "json")

    logging.getLogger("uvicorn.error").info("server started")

    line = json.loads(capsys.readouterr().out.strip())
    assert line["event"] == "server started"
    assert line["logger"] == "uvicorn.error"


def test_level_filters_lower_levels(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING", "json")

    structlog.get_logger("test").info("hidden")

    assert capsys.readouterr().out == ""
