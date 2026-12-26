# Build stage: install the API and its dependencies into /app/.venv with uv.
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS build

ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app

# Dependencies first, so this layer is cached until the lockfile changes.
COPY pyproject.toml uv.lock ./
COPY services/api/pyproject.toml services/api/pyproject.toml
COPY libs/sentinel_common/pyproject.toml libs/sentinel_common/pyproject.toml
RUN uv sync --frozen --no-dev --no-install-workspace --package sentinel-api

COPY services/api services/api
COPY libs/sentinel_common libs/sentinel_common
RUN uv sync --frozen --no-dev --no-editable --package sentinel-api

# Runtime stage: only Python and the virtual env, running as a non-root user.
FROM python:3.12-slim-bookworm

RUN useradd --create-home --uid 10001 sentinel
COPY --from=build --chown=sentinel:sentinel /app/.venv /app/.venv
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
USER sentinel
WORKDIR /app

EXPOSE 8000
CMD ["python", "-m", "sentinel_api"]
