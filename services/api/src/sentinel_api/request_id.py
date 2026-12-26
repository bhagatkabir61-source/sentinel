"""Request ID middleware.

Every request gets an ID: the caller's ``X-Request-ID`` if it is well-formed,
otherwise a new UUID. The ID is bound to the logging context, so every log line
written while handling the request carries ``request_id``, and it is returned in
the ``X-Request-ID`` response header. One ``request`` log line is written per request.
"""

import re
import time
import uuid
from collections.abc import Awaitable, Callable

import structlog
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse

HEADER = "X-Request-ID"
# Accept only short, plain IDs from callers, so they cannot inject odd text into logs.
_VALID_ID = re.compile(r"^[A-Za-z0-9._-]{1,128}$")

log = structlog.get_logger(__name__)


async def request_id_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    incoming = request.headers.get(HEADER)
    request_id = incoming if incoming and _VALID_ID.match(incoming) else uuid.uuid4().hex

    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    start = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled_error", method=request.method, path=request.url.path)
            response = JSONResponse(
                {"detail": "Internal Server Error"},
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        response.headers[HEADER] = request_id
        log.info(
            "request",
            method=request.method,
            path=request.url.path,
            status=response.status_code,
            duration_ms=round((time.perf_counter() - start) * 1000, 2),
        )
        return response
    finally:
        structlog.contextvars.clear_contextvars()
