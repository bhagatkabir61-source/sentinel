# Sentinel API

The FastAPI backend: every HTTP endpoint in Sentinel lives here. Run it with `make up` from the repo root, or locally with `uv run python -m sentinel_api` (set `SENTINEL_DATABASE_URL` to a `localhost` URL).

| Feature | Module | Design |
|---|---|---|
| App skeleton, health checks | 00 | [brief](../../docs/modules/00-project-foundation.md) |
| Tenants, facilities, teams, API keys | 01 | [architecture](../../specs/001-multi-tenant-foundation/architecture.md) |
| Sources, services, dependencies | 02 | [brief](../../docs/modules/02-service-registry.md) |
| Event ingestion | 04 | [brief](../../docs/modules/04-event-ingestion.md) |
| Incidents | 08 | [brief](../../docs/modules/08-incident-management.md) |

Code needed by more than one service goes in `libs/sentinel_common/`, not here.
