"""Builds the FastAPI app. Each module adds its router in ``create_app``."""

from fastapi import FastAPI

from sentinel_api import __version__, health
from sentinel_api.health import DatabaseCheck, postgres_check
from sentinel_api.request_id import request_id_middleware
from sentinel_common.config import Settings
from sentinel_common.logging import configure_logging


def create_app(
    settings: Settings | None = None, *, check_database: DatabaseCheck | None = None
) -> FastAPI:
    """Create the API. Tests pass their own settings and database check."""
    settings = settings or Settings()  # values come from the env
    configure_logging(settings.log_level, settings.log_format)

    app = FastAPI(title="Sentinel API", version=__version__)
    app.state.settings = settings
    app.state.check_database = check_database or postgres_check(str(settings.database_url))

    app.middleware("http")(request_id_middleware)
    app.include_router(health.router)
    return app
