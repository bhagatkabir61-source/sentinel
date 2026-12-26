# Module 00 — Project Foundation

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| ✅ Done | M1 | — | every module | FR-71, FR-73, NFR-08, NFR-10 |

**Folders:** `services/api/` and `libs/sentinel_common/`

## 1. Purpose
Set up an empty but working project: one command starts the API and the database. It has no hospital features yet; those start in Module 01.

## 2. What you'll learn
- Organizing several Python packages in one repo (**uv workspace**).
- FastAPI basics.
- Running an app and a database together with **Docker Compose**.
- Reading settings from environment variables.
- Writing logs that are easy to search.
- Checking code automatically with linting, type checks and tests.

## 3. What we build

| Part | What it does |
|---|---|
| **API** | A small FastAPI app with two health endpoints |
| **Database** | Postgres running in Docker, with no tables yet |
| **Settings** | Read from `SENTINEL_*` environment variables; a wrong value stops the app at startup |
| **Logs** | JSON in Docker, readable text on your laptop |
| **Request ID** | Every request gets an ID, shown in its logs and in the `X-Request-ID` response header |
| **Code checks** | Ruff (style), mypy (types), Pytest (tests), and pre-commit to run checks before each commit |
| **Project files** | `.env.example`, `.gitignore` and a short `README.md` pointing to `docs/` |

**Not in this module:** database tables (Module 01) and a CI pipeline (optional, later).

## 4. Design

**Folders**
```
services/api/src/sentinel_api/
  main.py        # creates the app: create_app()
  health.py      # the two health endpoints
  request_id.py  # X-Request-ID middleware + one log line per request
  __main__.py    # entrypoint: validate settings, run uvicorn
libs/sentinel_common/src/sentinel_common/
  config.py      # settings, shared by all services
  logging.py     # log setup, shared by all services
```

**Health endpoints**

| Endpoint | Question it answers | Database is down |
|---|---|---|
| `GET /health/live` | Is the app running? | still `200` |
| `GET /health/ready` | Can the app do its work? | `503` |

They are separate so that a database problem doesn't make Docker restart a healthy app.

**Settings**

| Name | Example |
|---|---|
| `SENTINEL_ENV` | `local` |
| `SENTINEL_LOG_LEVEL` | `INFO` |
| `SENTINEL_LOG_FORMAT` | `console` (laptop) or `json` (Docker) |
| `SENTINEL_DATABASE_URL` | `postgresql://user:password@postgres:5432/sentinel` |

**Commands**

| Command | What it does |
|---|---|
| `make up` / `make down` | Start / stop everything |
| `make logs` | Show the logs |
| `make test` | Run the tests |
| `make lint` | Check style and types |
| `make typecheck` | Check types only |
| `make fmt` | Format the code |

## 5. Key decisions

**Decided**

| Decision | Why | Rejected alternative |
|---|---|---|
| One repo for all services | Shared code stays in sync. | One repo per service — extra work at this size. |
| Create the app with `create_app()` | Tests can start it with test settings. | One global app — harder to test. |
| JSON logs with structlog | Easy to search by request or tenant. | Plain text — hard to search. |
| Async database access (psycopg 3 async) | FastAPI is async; a blocking driver would stall the event loop. psycopg arrives here (not 01) because `/health/ready` needs it. | Sync driver in a thread pool — extra moving parts. |
| Log format set by `SENTINEL_LOG_FORMAT` (`json` / `console`) | Explicit; Compose sets `json`, `.env` defaults to `console`. | Guessing from `SENTINEL_ENV` — hidden coupling. |
| Run with `python -m sentinel_api` | Settings are checked first and a bad value prints a clear error without echoing secrets; uvicorn's own log config is turned off so all logs are JSON. | `uvicorn` CLI — its logging overrides ours. |

## 6. Done when
All verified on 2026-12-26.

- [x] On a fresh clone, copying `.env.example` to `.env` and running `make up` starts the API and Postgres.
- [x] `/health/live` returns `200`.
- [x] `/health/ready` returns `200`, and `503` when Postgres is stopped.
- [x] In Docker, every log line is JSON, and request logs include `request_id`.
- [x] `make lint` and `make test` pass.
- [x] The API docs open at `http://localhost:8000/docs`.
- [x] No secrets are in git, and `.env` is ignored.

## 7. Break-it exercises
- Stop Postgres. What do the two health endpoints return, and why?
- Set `SENTINEL_LOG_LEVEL` to a wrong value. Does the app stop with a clear error?
- Remove the Postgres health check from Docker Compose and restart. Does the API start too early?

All three exercises done on 2026-12-26; results matched the design (`/health/live` stays `200` while `/health/ready` is `503`; a bad setting stops the API with a clear error; the Compose health check is what keeps the API from starting before Postgres).

## 8. What later modules reuse
- Settings and logging from `sentinel_common`.
- `create_app()`, where each new router is added.
- `docker-compose.yml`, where each new tool is added.
