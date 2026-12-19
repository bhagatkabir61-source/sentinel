# Sentinel — Requirements

> **Sentinel: Healthcare Incident Intelligence Platform**
> This document defines *what* Sentinel must do and *how we know it is done*.
> For *how* we build it, see [DEVELOPMENT.md](./DEVELOPMENT.md). For *how data moves*, see [WORKFLOW.md](./WORKFLOW.md).

| Field | Value |
|---|---|
| Document status | Draft v1 |
| Source | `Sentinel_Healthcare_Project_Overview.pdf` + design review gaps |
| Last updated | 2026-12-13 |

---

## 1. Problem statement

Hospitals run many separate IT systems such as Electronic Health Records (EHR/EMR), Laboratory Information Systems (LIS), Radiology / Picture Archiving and Communication Systems (RIS/PACS), Pharmacy Management Systems, and the infrastructure under them (servers, databases, networks).

When one of these systems or an integration between them fails, the symptoms show up **in many places at once**:

- The LIS result processor slows down → lab results stop reaching the EHR → EHR users see "pending results" errors.
- The shared database runs out of connections → EHR, LIS and Pharmacy all start throwing errors at the same time.

Today an IT team sees these as **dozens of unrelated alerts in different tools**. They lose time figuring out which alerts belong together, which one is the actual cause, and who should fix it.

**Sentinel solves this by:**

1. Collecting operational events from all healthcare systems into one place.
2. Detecting abnormal behavior (errors, latency, backlogs, downtime).
3. Grouping related alerts into a **single incident**.
4. Using AI to suggest a summary, severity and probable cause (as a *hypothesis*, not a fact).
5. Notifying the team responsible for fixing it.

**Goal:** reduce the time to **identify**, **understand** and **respond to** healthcare IT disruptions.

---

## 2. Core concepts (glossary)

These terms are used precisely across all documents and code.

| Term | Meaning | Example |
|---|---|---|
| **Tenant** | One healthcare organization or hospital group. The unit of data isolation. | "Apollo", "Fortis" |
| **Facility** | A physical site (hospital branch) belonging to a tenant. | "Apollo-Bhubaneswar" |
| **Source** | A registered system that sends events to Sentinel. Belongs to one tenant and one facility. Has its own API key. | "Apollo-Kolkata LIS" |
| **Source type** | The kind of system a source is. | `EHR`, `LIS`, `PACS`, `PHARMACY`, `INFRA` |
| **Service** | A named component inside a source that emits events. | `lab-result-processor` |
| **Service dependency** | "Service X depends on service Y". Used to explain cascading failures. | `ehr-results-view` → depends on → `lab-result-processor` |
| **Team** | A group of people responsible for one or more services. Notified by email. | "Lab Systems Team" → `lab-oncall@apollo.example` |
| **Event** | A single thing that happened, as reported by a source. Raw fact, not a judgement. | "Processing time was 12 s, 450 jobs pending" |
| **Alert** | Sentinel's judgement that something is **abnormal**, produced by a detection rule over events. | "LIS processing delay > 10 s for 5 minutes" |
| **Incident** | A group of **related alerts** that needs human investigation. Has a lifecycle and an owner. | "Lab results delayed across Apollo Kolkata" |
| **Triage** | AI-assisted suggestion of summary, severity, probable cause and responsible team for an incident. | — |
| **DLQ** | Dead-letter queue: where messages go after they fail processing too many times, so they are not lost. | — |

**Rule of thumb:** *event = it happened · alert = it's abnormal · incident = it needs a human.*

---

## 3. Users (personas)

| Persona | What they need from Sentinel |
|---|---|
| **Hospital IT on-call engineer** | Get notified once per real problem (not once per symptom), see what's affected, a likely cause, and where to start. |
| **Hospital IT manager** | See trends: which systems fail most, how long incidents last, error/latency trends per facility. |
| **Integration engineer** (at the hospital) | Register a system as a source, get an API key, send events in a documented format, get clear errors when the format is wrong. |
| **Sentinel platform admin** (us) | Create tenants, manage the platform, replay failed events, monitor Sentinel's own health. |

---

## 4. Functional requirements

IDs are referenced from module documents. Each requirement maps to a module in [DEVELOPMENT.md](./DEVELOPMENT.md).

### 4.1 Tenancy & configuration

| ID | Requirement |
|---|---|
| FR-01 | The platform admin can create, list, update and deactivate **tenants**. |
| FR-02 | Each tenant can have multiple **facilities**. |
| FR-03 | Each tenant can define **teams**, each with one or more notification **email addresses**. |
| FR-04 | Each tenant can register **sources** (EHR, LIS, PACS, Pharmacy, Infra), each tied to exactly one facility. |
| FR-05 | Each source gets one or more **API keys**. Keys are shown only once at creation, stored hashed, and can be revoked/rotated. |
| FR-06 | Each tenant can define **services**, their **owning team**, and **dependencies** between services. |
| FR-07 | Read APIs (incidents, alerts, analytics) are scoped to one tenant. A tenant can **never** read another tenant's data. |

### 4.2 Event simulation

| ID | Requirement |
|---|---|
| FR-10 | Simulators exist for EHR, LIS, PACS, Pharmacy and Infrastructure. |
| FR-11 | Each simulator supports **normal**, **failure** and **load** modes. |
| FR-12 | Simulators can run **scripted scenarios** (e.g., "LIS fails at minute 5, EHR degrades at minute 6") with a known **expected outcome** (ground truth) used to test detection and correlation. |
| FR-13 | Simulators send events through the **same ingestion API** a real integration would use. |
| FR-14 | Simulated events contain **operational metadata only** — no patient-identifiable or clinical data. |

### 4.3 Ingestion

| ID | Requirement |
|---|---|
| FR-20 | Sources send events over HTTP (single event and batch endpoints). |
| FR-21 | Every request is **authenticated** by source API key. |
| FR-22 | Tenant, facility and source are **derived from the API key**, never trusted from the payload. |
| FR-23 | Events are **validated** against a versioned schema. Invalid events are rejected with a clear error. |
| FR-24 | Accepted events are **enriched** with ingestion metadata (received time, source/tenant/facility IDs, schema version). |
| FR-25 | Payload size limits and per-source **rate limits** are enforced. |
| FR-26 | The API acknowledges an event **only after Kafka confirms** it was stored. |

### 4.4 Processing & storage

| ID | Requirement |
|---|---|
| FR-30 | Events are consumed from Kafka by consumer groups and written to ClickHouse. |
| FR-31 | Duplicate events (same tenant + source + `event_id`) are **not double counted**. |
| FR-32 | Transient failures are **retried with a bound**; permanently failing events go to a **DLQ** with the error reason. |
| FR-33 | DLQ events can be **replayed** after the problem is fixed. Manual for now. |
| FR-34 | Historical analytics: event volume, error rate, latency and queue/backlog trends per tenant, facility, source and service over time. |

### 4.5 Detection, correlation & incidents

| ID | Requirement |
|---|---|
| FR-40 | Detection rules (thresholds over time windows) produce **alerts** (e.g., LIS delay, EHR error rate, PACS upload failures). Dectection rule is If this number, measured over the last N minutes, is above this limit, and has stayed that way for M minutes, raise an alert. |
| FR-41 | The same ongoing condition does not create a new alert every evaluation (alert de-duplication / "still firing"). Alerts **resolve** when the condition clears. |
| FR-42 | Related alerts are **correlated** into one incident using tenant, facility, time window and the **service dependency map**. |
| FR-43 | Incidents have a lifecycle: `open → acknowledged → resolved` (and can be reopened). |
| FR-44 | Incidents can be listed, filtered, viewed (with linked alerts), assigned, acknowledged and resolved through the API. |
| FR-45 | Every incident state change is recorded in an **incident timeline** (who/what changed it, when). |

### 4.6 AI triage

| ID | Requirement |
|---|---|
| FR-50 | When an incident is created or significantly changes, the AI suggests: summary, severity, probable cause, responsible team and next investigation steps. |
| FR-51 | AI output is **structured** (fixed schema) and **validated**. |
| FR-52 | AI output is **grounded**: the probable cause must reference alerts/services actually in the incident. Ungrounded output is rejected. |
| FR-53 | If the AI fails, times out or returns invalid output, a **rule-based fallback** summary is used. The incident is never blocked by AI. |
| FR-54 | AI output is labelled as a **suggestion/hypothesis** everywhere it appears. |

### 4.7 Notification

| ID | Requirement |
|---|---|
| FR-60 | When an incident is opened (and on key changes), the **owning team** is notified by **email**. |
| FR-61 | Notifications are **reliable**: if the incident is saved, the notification is eventually sent (transactional outbox), and not sent twice for the same change. |
| FR-62 | Notifications include incident summary, affected services/facility, severity, AI suggestion (labelled) and a link/ID for follow-up. |
| FR-63 | Updates for the same incident (triage, severity change, resolved) arrive in the **same email thread**. |
| FR-64 | *(Optional, after v1)* Additional notification channels such as **Slack** and **webhooks** can be added without changing the notification pipeline. |

### 4.8 Operations

| ID | Requirement |
|---|---|
| FR-70 | Every service exposes **health** endpoints and **Prometheus metrics**. |
| FR-71 | All services write **structured (JSON) logs** with tenant and correlation IDs. |
| FR-72 | Grafana dashboards show Sentinel's own health (throughput, latency, consumer lag, DLQ size, errors) and operational analytics. |
| FR-73 | The whole system starts locally with **one command** (Docker Compose). |
| FR-74 | The system can be deployed to **AWS**. |

---

## 5. Non-functional requirements

Targets are **initial** and will be measured and revised in Module 12 (load testing). Hardware reference: a developer laptop running Docker Compose.

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Throughput | Ingestion sustains **≥ 1,000 events/s** locally without growing consumer lag. |
| NFR-02 | Latency | Ingestion API **p95 < 50 ms** per request (including Kafka ack). |
| NFR-03 | Freshness | Event visible in ClickHouse **p95 < 5 s** after ingestion. |
| NFR-04 | Time to detect | In scripted scenarios, incident created **< 2 min** after failure starts; notification **< 30 s** after incident creation. |
| NFR-05 | Durability | **Zero event loss** when a consumer crashes or restarts (at-least-once delivery, verified by test). |
| NFR-06 | Correctness | Duplicates never double count in analytics or create duplicate alerts/incidents/notifications. |
| NFR-07 | Isolation | **Zero cross-tenant data access**, verified by automated tests on every read API. |
| NFR-08 | Security | API keys stored hashed; secrets never in git or logs; no PHI in any payload. |
| NFR-09 | Resilience | Kafka, ClickHouse or the LLM being temporarily down must not lose data; the system recovers when they return. |
| NFR-10 | Testability | Every module has automated tests; integration tests use real dependencies via Testcontainers. |
| NFR-11 | Explainability | Every tool and design choice is documented with a reason (see DEVELOPMENT.md and module docs). |

---

## 6. Overall acceptance criteria

Sentinel v1 is **done** when all of the following can be demonstrated end-to-end:

1. **Two tenants** ("Hospital Group A" with 2 facilities, "Hospital Group B" with 1 facility) are registered with their sources, services, dependencies and teams.
2. All five simulators run against both tenants in **normal mode**, and events flow FastAPI → Kafka → consumers → ClickHouse; Grafana shows volume, error-rate and latency trends per tenant/facility/source.
3. Sending a **malformed event** returns a clear 4xx error; sending with a **wrong/revoked API key** returns 401; a payload claiming another tenant's ID cannot write into that tenant.
4. Sending the **same event twice** does not change analytics counts.
5. **Killing a consumer** mid-stream and restarting it loses no events (counts match what was sent).
6. A **poison event** ends up in the DLQ with an error reason, and can be **replayed** after a fix.
7. Running the scripted **"LIS outage cascades to EHR"** scenario produces:
   - alerts for LIS delay and EHR errors,
   - **one** correlated incident (not two), with LIS identified as upstream,
   - an AI triage suggestion (or fallback) that references the actual alerts,
   - **one** "incident opened" email to the Lab Systems team.
8. Resolving the failure in the simulator makes the alerts resolve; the incident can then be resolved via API, and its timeline shows every change.
9. With the **LLM disabled/unreachable**, scenario 7 still produces an incident and notification using the fallback.
10. Tenant A's API credentials **cannot** see Tenant B's incidents, alerts or analytics (automated tests).
11. A **load test** report exists showing throughput, latency and consumer lag against NFR-01..03.
12. The system runs on **AWS** with the same scenarios passing.
13. Every module doc in `docs/modules/` is marked **Done**, with its acceptance criteria checked.

---

## 7. Scope boundaries

### In scope (v1)
- Backend services, APIs, event pipeline, detection, correlation, AI triage, notification.
- Simulated healthcare systems only.
- API-key authentication for sources; admin key and tenant-scoped read keys for APIs.
- Docker Compose locally; AWS deployment at the end.

### Out of scope (v1)
| Item | Why out of scope |
|---|---|
| Real hospital integrations (HL7, FHIR feeds) | Simulators use the same ingestion API, so real integrations can be added later without redesign. |
| Patient-identifiable / clinical data | Regulatory risk (HIPAA etc.) and not needed for operational monitoring. |
| Full user management / OAuth / SSO | API keys are enough to demonstrate tenant isolation. |
| Automatic remediation in hospital systems | Sentinel advises; humans act. Acting on clinical systems is high-risk. |
| Frontend / UI | Backend-first; Grafana + API cover visibility. |
| Spark, Flink, Airflow, dbt, Kubernetes | Not needed at this scale; would add complexity without teaching the core ideas. |
| Embedding-based correlation, ML anomaly detection | Later enhancements after deterministic rules work. |
| Slack and webhook notifications | Email is enough to notify teams in v1; Slack and webhooks are an **optional** final module (14) once everything else works. |

---

## 8. Constraints & assumptions

- **Language:** Python for all services.
- **Data:** shared infrastructure, tenant-aware access (no database or Kafka cluster per tenant in v1).
- **Delivery semantics:** Kafka gives at-least-once delivery; correctness comes from idempotent processing, not exactly-once magic.
- **AI is advisory:** AI output is a hypothesis; Sentinel works without it.
- **Time:** all timestamps are UTC. Events carry **event time** (from the source) and **received time** (from Sentinel).
- **Cost:** AWS deployment should be possible on a small budget (avoid always-on managed services where a container works).

---

## 9. Traceability

| Requirement group | Module(s) |
|---|---|
| FR-01..03, FR-07 | [01 Multi-Tenant Foundation](./modules/01-multi-tenant-foundation.md) |
| FR-04..06 | [02 Service Registry](./modules/02-service-registry.md) |
| FR-10..14 | [03 Event Simulators](./modules/03-event-simulators.md) |
| FR-20..26 | [04 Event Ingestion](./modules/04-event-ingestion.md) |
| FR-32..33 | [05 Event Consumption](./modules/05-event-consumption.md) |
| FR-30..31, FR-34 | [06 Event Processing & Storage](./modules/06-event-processing-storage.md) |
| FR-40..41 | [07 Anomaly Detection](./modules/07-anomaly-detection.md) |
| FR-43..45 | [08 Incident Management](./modules/08-incident-management.md) |
| FR-42 | [09 Alert Correlation](./modules/09-alert-correlation.md) |
| FR-50..54 | [10 AI Triage](./modules/10-ai-triage.md) |
| FR-60..63 | [11 Notifications](./modules/11-notifications.md) |
| FR-64 | [14 Slack & Webhook Notifications (optional)](./modules/14-optional-slack-webhooks.md) |
| FR-70..72, NFR-01..06, NFR-09 | [12 Observability, Reliability & Load](./modules/12-observability-reliability-load.md) |
| FR-74 | [13 AWS Deployment](./modules/13-aws-deployment.md) |
| FR-73, NFR-10 | [00 Project Foundation](./modules/00-project-foundation.md) (and every module) |
