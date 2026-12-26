# Sentinel

Multi-tenant incident intelligence for hospital IT systems. The design lives in [`docs/`](./docs/):
[requirements](./docs/REQUIREMENT.md) · [development guide](./docs/DEVELOPMENT.md) · [workflow](./docs/WORKFLOW.md) · [modules](./docs/modules/).

## Quick start

Needs [Docker](https://docs.docker.com/get-docker/) and [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env      # then change POSTGRES_PASSWORD and the matching SENTINEL_DATABASE_URL
make up                   # API + Postgres
curl localhost:8000/health/ready
open http://localhost:8000/docs
```

## Development

```bash
make install    # uv sync + pre-commit hook
make test       # pytest
make lint       # ruff + mypy
make fmt        # format
make help       # every command
```

| Folder | What's in it |
|---|---|
| `services/api/` | FastAPI app |
| `libs/sentinel_common/` | Settings and logging shared by every service |
| `infra/docker/` | Dockerfiles |
