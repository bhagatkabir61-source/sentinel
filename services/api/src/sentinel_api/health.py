"""Health endpoints.

``/health/live`` answers "is the process running?" and never touches the database,
so a database outage does not make Docker restart a healthy API.
``/health/ready`` answers "can the API do its work?" and returns 503 while the
database is unreachable.
"""

import asyncio
from collections.abc import Awaitable, Callable

import psycopg
import structlog
from fastapi import APIRouter, Request, Response, status

log = structlog.get_logger(__name__)

router = APIRouter(prefix="/health", tags=["health"])

DatabaseCheck = Callable[[], Awaitable[None]]
"""Raises if the database cannot be reached; returns ``None`` if it can."""

READY_TIMEOUT_SECONDS = 2.0


def postgres_check(database_url: str) -> DatabaseCheck:
    """Build a check that opens a connection and runs ``SELECT 1``."""

    async def check() -> None:
        async with await psycopg.AsyncConnection.connect(
            database_url, connect_timeout=int(READY_TIMEOUT_SECONDS)
        ) as conn:
            await conn.execute("SELECT 1")

    return check


@router.get("/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get(
    "/ready",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"description": "A dependency is down"}},
)
async def ready(request: Request, response: Response) -> dict[str, object]:
    check: DatabaseCheck = request.app.state.check_database
    try:
        async with asyncio.timeout(READY_TIMEOUT_SECONDS):
            await check()
    except Exception as exc:
        # Log the error type only: driver messages can contain connection details.
        log.warning("readiness_check_failed", dependency="database", error=type(exc).__name__)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable", "checks": {"database": "down"}}
    return {"status": "ok", "checks": {"database": "up"}}
