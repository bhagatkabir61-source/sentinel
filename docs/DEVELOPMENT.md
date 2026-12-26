# Sentinel — Development Guide

> How we build Sentinel: in **modules**, each one standing on the ones before it.
> *What* we build → [REQUIREMENT.md](./REQUIREMENT.md) · *How data flows* → [WORKFLOW.md](./WORKFLOW.md) · *Module details* → [`docs/modules/`](./modules/)

---

## 1. Development principles

1. **Build in layers.** Every module depends only on modules before it. When a module is done, it works on its own and the next module builds on top of it — we never build something that can only be tested "later".
2. **A tool enters the project only when a module needs it.** Kafka doesn't appear until Module 04, ClickHouse until Module 06. If you can't say which module needs a tool and why, it doesn't belong.
3. **Every decision has a written reason.** Each module doc has a *Key decisions* section: what we chose, what we rejected, and why.
4. **Done means proven.** A module is done only when its acceptance criteria pass as automated tests (or a documented manual check where automation isn't sensible).
5. **Break it on purpose.** Each module has "break-it" exercises: kill things, send bad data, watch what happens. That's how reliability is actually learned.
6. **Simple first, then better.** Deterministic rules before statistics; rules before embeddings; Docker Compose before AWS.

---

## 2. Module lifecycle

Every module goes through the same steps. Status values used in module docs: `📝 Planned` → `🔍 Pre-dev` → `🚧 In progress` → `✅ Done`.

```mermaid
flowchart LR
    A[📝 Planned] --> B[🔍 Pre-dev<br/>re-read module doc<br/>resolve open decisions<br/>update WORKFLOW.md section]
    B --> C[🚧 In progress<br/>build + tests]
    C --> D[Verify<br/>acceptance criteria<br/>break-it exercises]
    D --> E[✅ Done<br/>update docs to match reality]
    D -- fails --> C
```

### Spec-driven development with GitHub Spec Kit

We develop each module with **[GitHub Spec Kit](https://github.com/github/spec-kit)**, which follows a spec-driven process: first write *what* the module must do, then *how* to build it, then break it into tasks, and only then write code. This fits our "every decision has a written reason" principle.

| Module lifecycle step | Spec Kit step | Output |
|---|---|---|
| (once, project-wide) | `/speckit.constitution` | Project rules every spec and plan is checked against (built from §1 principles + `REQUIREMENT.md` constraints) |
| 🔍 Pre-dev — what & why | `/speckit.specify` (input: the module doc in `docs/modules/`) | `spec.md`: user stories and acceptance scenarios |
| 🔍 Pre-dev — open decisions | `/speckit.clarify` | Open decisions answered and recorded in the spec |
| 🔍 Pre-dev — how | `/speckit.plan` | Technical plan, data model, contracts |
| 🔍 Pre-dev — work breakdown | `/speckit.tasks` (+ `/speckit.analyze` to check consistency) | `tasks.md`: ordered task list |
| 🚧 In progress | `/speckit.implement` | Code + tests |

**How module docs and specs relate:** `docs/modules/NN-*.md` is the **brief** (purpose, learning goals, scope, acceptance criteria, break-it exercises) that feeds `/speckit.specify`. The generated spec folder holds the **detailed** spec, plan and tasks for that module. Each spec references the `FR-xx` / `NFR-xx` IDs from [REQUIREMENT.md](./REQUIREMENT.md) it covers.

**Learning rule:** implement **task by task**, not a whole module in one go. After each task, review the generated code until you can explain every part of it, then mark the task done.

**Pre-dev checklist (before writing code for a module):**
- [ ] Re-read the module doc; adjust scope if earlier modules taught us something.
- [ ] Resolve every item under *Open decisions* and move it to *Decided* with a reason.
- [ ] Write the module's section in [WORKFLOW.md](./WORKFLOW.md) (exact flow for this module).
- [ ] Confirm the tools it introduces are listed in §5 below.

**Done checklist:**
- [ ] All tasks in the module's Spec Kit `tasks.md` are complete and reviewed.
- [ ] All acceptance criteria pass.
- [ ] Break-it exercises done; findings noted in the module doc.
- [ ] Module doc + WORKFLOW.md section reflect what was *actually* built.
- [ ] Status set to `✅ Done` here and in the module doc.

---

## 3. Module map

```mermaid
flowchart TD
    M00[00 Project Foundation] --> M01[01 Multi-Tenant Foundation]
    M01 --> M02[02 Service Registry]
    M02 --> M03[03 Event Simulators]
    M03 --> M04[04 Event Ingestion]
    M04 --> M05[05 Event Consumption]
    M05 --> M06[06 Event Processing & Storage]
    M06 --> M07[07 Anomaly Detection]
    M07 --> M08[08 Incident Management]
    M08 --> M09[09 Alert Correlation]
    M09 --> M10[10 AI Triage]
    M10 --> M11[11 Notifications]
    M11 --> M12[12 Observability, Reliability & Load]
    M12 --> M13[13 AWS Deployment]
    M13 -.optional.-> M14[14 Slack & Webhooks]
```

> **Order change vs. the original PDF:** *Incident Management* (08) comes **before** *Alert Correlation* (09). Correlation creates and updates incidents, so the incident model and lifecycle must exist first. Also added: **Module 00** (foundation) and **Module 12/13** split out shared concerns (observability, load, AWS) that the PDF grouped under "Delivery & operations".

---

## 4. Modules overview

Folders are inside `services/`, and `api/…/` means `api/src/sentinel_api/`. `infra/` is in the repo root.

| # | Module | Folder | What it delivers | Builds on | Introduces | Status |
|---|---|---|---|---|---|---|
| 00 | [Project Foundation](./modules/00-project-foundation.md) | `api/` | Repo layout, tooling, config, logging, Docker Compose with Postgres, a health-checked FastAPI app, test setup. | — | Python, uv, Ruff, mypy, Pytest, FastAPI, Uvicorn, Pydantic Settings, structlog, psycopg 3, Docker Compose, PostgreSQL | 🚧 In progress |
| 01 | [Multi-Tenant Foundation](./modules/01-multi-tenant-foundation.md) | `api/…/tenants/` | Tenants, facilities, teams; admin API key; tenant-scoped access pattern every later API uses. | 00 | SQLAlchemy, Alembic, Testcontainers | 📝 Planned |
| 02 | [Service Registry](./modules/02-service-registry.md) | `api/…/registry/` | Sources with hashed API keys; services, service ownership (team) and service dependency map. Seed script for 2 sample hospitals. | 01 | — | 📝 Planned |
| 03 | [Event Simulators](./modules/03-event-simulators.md) | `simulators/` | Versioned event schema (shared package); EHR/LIS/PACS/Pharmacy/Infra simulators with normal/failure/load modes and scripted scenarios. | 02 | httpx | 📝 Planned |
| 04 | [Event Ingestion](./modules/04-event-ingestion.md) | `api/…/ingestion/` | `POST /v1/events` (+ batch): auth by API key, derive tenant, validate, enrich, rate limit, publish to Kafka, ack after broker confirms. | 03 | Apache Kafka (KRaft), confluent-kafka, Kafka UI | 📝 Planned |
| 05 | [Event Consumption](./modules/05-event-consumption.md) | `processor/` | Consumer framework: consumer groups, manual offset commits, bounded retries, DLQ, replay tool. | 04 | — | 📝 Planned |
| 06 | [Event Processing & Storage](./modules/06-event-processing-storage.md) | `processor/` | Normalize and deduplicate events; ClickHouse event table + sink; analytics queries/API; Grafana operational dashboards. | 05 | ClickHouse, clickhouse-connect, Grafana | 📝 Planned |
| 07 | [Anomaly Detection](./modules/07-anomaly-detection.md) | `detector/` | Rule-based detection over ClickHouse windows → alerts in Postgres; alert lifecycle (firing/resolved); transactional outbox → `alerts` topic. | 06 | Transactional outbox pattern | 📝 Planned |
| 08 | [Incident Management](./modules/08-incident-management.md) | `api/…/incidents/` | Incident model, lifecycle, timeline, linked alerts, tenant-scoped incident API. | 07 | — | 📝 Planned |
| 09 | [Alert Correlation](./modules/09-alert-correlation.md) | `correlator/` | Consume alerts; group by tenant/facility/time window/dependency map into incidents. | 08 | — | 📝 Planned |
| 10 | [AI Triage](./modules/10-ai-triage.md) | `triage/` | LLM triage with structured output, validation, grounding checks, rule-based fallback. | 09 | Anthropic Claude API | 📝 Planned |
| 11 | [Notifications](./modules/11-notifications.md) | `notifier/` | Route incidents to owning team; **email** delivery via outbox; idempotent, retried, threaded notifications. | 10 | SMTP (`smtplib`), Jinja2, Mailpit | 📝 Planned |
| 12 | [Observability, Reliability & Load](./modules/12-observability-reliability-load.md) | all services | Prometheus metrics everywhere, Grafana health dashboards, failure-injection tests, load tests + report. | 11 | Prometheus, prometheus-client, Locust | 📝 Planned |
| 13 | [AWS Deployment](./modules/13-aws-deployment.md) | `infra/aws/` | Run the full system on AWS; scenarios pass in the cloud; email via Amazon SES. | 12 | AWS (EC2, ECR, IAM, SES, S3/CloudWatch as needed) | 📝 Planned |
| 14 | [Slack & Webhook Notifications *(optional)*](./modules/14-optional-slack-webhooks.md) | `notifier/` | Slack and generic webhooks as extra channels, plugged into the Module 11 channel interface. Built only after v1 is done. | 13 | Slack incoming webhooks | ⏸️ Optional |

### Delivery milestones

| Milestone | Modules | Outcome you can demo |
|---|---|---|
| **M1 — Foundation & tenancy** | 00–02 | Two sample hospitals registered with sources, API keys, services, dependencies and teams. |
| **M2 — End-to-end ingestion** | 03–05 | Simulators send events through FastAPI → Kafka → consumers; retries, DLQ and replay work. |
| **M3 — Analytics** | 06 | Events deduplicated and stored in ClickHouse; Grafana shows trends per tenant/facility/source. |
| **M4 — Detection & incidents** | 07–10 | Scripted failure → alerts → one correlated incident → AI triage. |
| **M5 — Delivery & operations** | 11–13 | Email notifications, observability, load-test report, running on AWS. |
| *M6 — Optional extras* | 14 | Slack and webhook notifications in addition to email. |

---

## 5. Tech stack — what, why, and when it arrives

Everything in this table must be explainable in one sentence. If something is in the repo but not here, it shouldn't be there.

### 5.1 Language & developer tooling

| Tool | What it is (simple) | Why we use it | Arrives in |
|---|---|---|---|
| **Python 3.12** | The programming language for all services. | Great libraries for APIs, Kafka, data and LLMs; one language keeps learning focused. | 00 |
| **uv** | Fast Python package & virtual-env manager. | One tool for dependencies, lockfile and running commands; much faster than pip/poetry. | 00 |
| **Ruff** | Linter + formatter. | Catches bugs and keeps style consistent automatically; replaces flake8/black/isort with one tool. | 00 |
| **mypy** | Static type checker. | Finds type mistakes before running code; makes Pydantic/SQLAlchemy models safer. | 00 |
| **Pytest** | Test framework. | Standard in Python; simple fixtures make test setup reusable. | 00 |
| **Testcontainers** | Starts real Postgres/Kafka/ClickHouse in Docker *from tests*. | Integration tests run against the real thing, not mocks that behave differently. | 01 |
| **GitHub Spec Kit** (`specify` CLI + `/speckit.*` commands) | Toolkit for spec-driven development: spec → plan → tasks → implement. | Forces each module to be specified, planned and broken into reviewable tasks before code is written; keeps design reasons in writing. | 00 |
| **Makefile** | Shortcuts for common commands (`make up`, `make test`). | One place to see "how do I run X". | 00 |
| **pre-commit** | Runs Ruff/mypy before each commit. | Stops broken code from being committed. | 00 |

### 5.2 Services & APIs

| Tool | What it is (simple) | Why we use it | Arrives in |
|---|---|---|---|
| **FastAPI** | Python web framework for building APIs. | Async, fast, auto-generates OpenAPI docs, uses Pydantic for validation — perfect for an ingestion boundary. | 00 |
| **Uvicorn** | The server that runs FastAPI apps. | Standard ASGI server for FastAPI. | 00 |
| **Pydantic v2** | Data validation using Python type hints. | Validates event payloads and API inputs; one model = validation + docs + types. | 00 |
| **pydantic-settings** | Loads config from environment variables into typed objects. | 12-factor config: same code, different env per environment; no secrets in code. | 00 |
| **structlog** | Structured (JSON) logging. | Logs become searchable data (`tenant_id`, `event_id`), not just text. | 00 |
| **httpx** | HTTP client (sync + async). | Simulators send events to the API; also used in API tests. | 03 |

### 5.3 Data & messaging

| Tool | What it is (simple) | Why we use it | Arrives in |
|---|---|---|---|
| **PostgreSQL 16** | Relational (OLTP) database. | Holds data that is *changed* and must be *consistent*: tenants, sources, keys, alerts, incidents, outbox. Transactions + constraints. | 00 |
| **SQLAlchemy 2.0** | Python ORM / SQL toolkit. | Typed models and queries; makes the tenant-filter pattern reusable. | 01 |
| **Alembic** | Database migration tool for SQLAlchemy. | Schema changes are versioned files in git, applied the same way everywhere. | 01 |
| **psycopg 3** | Postgres driver. | Modern driver used by SQLAlchemy (sync + async); `/health/ready` uses it directly. | 00 |
| **Apache Kafka (KRaft mode)** | Distributed log / message broker. | Buffers events so ingestion isn't blocked by slow consumers; consumer groups let us scale and replay. KRaft = no ZooKeeper needed. | 04 |
| **confluent-kafka** | Python Kafka client (wraps librdkafka). | Most reliable and fastest Python client; supports idempotent producer, delivery callbacks, manual commits. | 04 |
| **Kafka UI** (dev only) | Web UI to browse topics, messages, consumer groups. | Lets you *see* partitions, offsets and lag while learning. | 04 |
| **ClickHouse** | Column-oriented analytics (OLAP) database. | Stores millions of append-only events and aggregates them in milliseconds (error rate per minute, p95 latency). Postgres would struggle at this volume. | 06 |
| **clickhouse-connect** | Python ClickHouse client. | Official client; efficient batch inserts. | 06 |

**Why two databases?** Postgres = *few rows, frequently updated, must be correct* (incidents, config). ClickHouse = *huge number of rows, never updated, aggregated a lot* (events). Each is great at one and poor at the other.

### 5.4 Intelligence & notification

| Tool | What it is (simple) | Why we use it | Arrives in |
|---|---|---|---|
| **Anthropic Claude API** (`anthropic` SDK) | Large language model API. | Turns a bundle of alerts into a readable summary + probable cause, with structured (schema-validated) output. Exact model chosen in Module 10. | 10 |
| **Email over SMTP** (Python `smtplib` + `email`) | The standard protocol for sending email; both libraries are built into Python. | Every hospital team already has email — no extra accounts or integrations. No third-party library needed. | 11 |
| **Jinja2** | Templating engine. | Renders the plain-text + HTML versions of notification emails from one set of templates, kept out of Python code. | 11 |
| **Mailpit** (dev only) | A fake SMTP server that catches every email and shows it in a web UI / API. | Test emails locally without sending real mail; tests can assert on what was "sent". | 11 |
| **Amazon SES** | AWS email-sending service with an SMTP interface. | Real email delivery in AWS; same SMTP code, only config changes. | 13 |
| **Slack incoming webhooks** *(optional)* | A URL that posts a message into a Slack channel. | Optional extra channel after v1; simplest Slack integration (no bot/OAuth). | 14 |

### 5.5 Observability & testing at scale

| Tool | What it is (simple) | Why we use it | Arrives in |
|---|---|---|---|
| **Grafana** | Dashboards over data sources. | One UI for both operational analytics (ClickHouse) and Sentinel's own health (Prometheus). | 06 |
| **Prometheus** | Time-series metrics database that scrapes `/metrics`. | Industry standard for service metrics: throughput, latency, consumer lag, DLQ size. | 12 |
| **prometheus-client** | Python library to expose metrics. | Adds counters/histograms to our services. | 12 |
| **Locust** | Load-testing tool written in Python. | Write load tests in Python; measure throughput and latency against NFRs. | 12 |

### 5.6 Infrastructure

| Tool | What it is (simple) | Why we use it | Arrives in |
|---|---|---|---|
| **Docker** | Packages each service with its dependencies into an image. | Same environment on every machine and in AWS. | 00 |
| **Docker Compose** | Runs many containers together from one file. | `make up` starts the whole platform locally. | 00 |
| **AWS** (EC2, ECR, IAM, CloudWatch) | Cloud provider. | Run Sentinel outside your laptop. Start with EC2 + Compose to keep cost low; managed services (MSK, RDS) are an optional upgrade. | 13 |

### 5.7 Deliberately **not** used (v1)

| Not used | Why not |
|---|---|
| Redis | Rate limits and dedup can start in-process / in ClickHouse; add only if a module proves the need. |
| Celery / RQ | Kafka consumers already are our background workers. |
| Kubernetes | Compose is enough at this scale; K8s would dominate learning time. |
| Spark / Flink | ClickHouse handles our aggregations; stream processing frameworks are overkill here. |
| Airflow / dbt | No batch ETL pipelines in v1. |
| Avro / Schema Registry | JSON + Pydantic + a `schema_version` field is enough; revisit if schemas evolve a lot. |
| Slack and webhooks (in v1) | Email covers notification needs; Slack and webhooks are an optional Module 14. |

---

## 6. Repository layout (target)

Grows module by module — folders appear only when their module starts.

```
incident-intelligence/
├── docs/                      # REQUIREMENT, DEVELOPMENT, WORKFLOW, modules/
├── specs/                     # Spec Kit: one folder per module (spec, plan, tasks)
├── services/
│   ├── api/                   # FastAPI: admin, registry, ingestion, incidents (00, 01, 02, 04, 08)
│   ├── processor/             # Kafka consumers: event sink, DLQ replay (05, 06)
│   ├── detector/              # Anomaly detection worker (07)
│   ├── correlator/            # Alert correlation worker (09)
│   ├── triage/                # AI triage worker (10)
│   ├── notifier/              # Notification worker (11)
│   └── simulators/            # Fake EHR/LIS/PACS/Pharmacy/Infra (03)
├── libs/
│   └── sentinel_common/       # Shared: config, logging, event schema, db, kafka helpers
├── infra/
│   ├── docker/                # Dockerfiles
│   ├── clickhouse/            # ClickHouse schema
│   ├── grafana/               # Provisioned dashboards
│   └── aws/                   # Deployment scripts (13)
├── tests/                     # Cross-service end-to-end tests
├── docker-compose.yml
├── Makefile
└── pyproject.toml             # uv workspace
```

**Why one repo (monorepo)?** Services share the event schema and helpers; one repo keeps them in sync and is simpler to learn from. **Why separate services?** Each worker scales and fails independently — which is exactly what we want to observe.

---

## 7. Conventions

| Area | Convention |
|---|---|
| Branches | One branch per module, as created by Spec Kit's `/speckit.specify`; merge to `main` when the module is Done. |
| Commits | Small, present tense: `add tenant model and migration`. |
| Config | Environment variables only (`SENTINEL_*`); `.env.example` committed, `.env` never. |
| IDs | UUIDs for database entities; `event_id` supplied by the source. |
| Time | UTC everywhere; ISO-8601 in JSON. |
| Tenancy | Every table with tenant data has `tenant_id`; every query on it filters by `tenant_id` (enforced by a shared helper, tested). |
| Kafka topics | `sentinel.<domain>.<name>` e.g. `sentinel.events.raw`, `sentinel.events.dlq`, `sentinel.alerts`. |
| Tests | `tests/unit` (fast, no Docker), `tests/integration` (Testcontainers). |
| Docs | Update the module doc and WORKFLOW.md in the same branch as the code. |
