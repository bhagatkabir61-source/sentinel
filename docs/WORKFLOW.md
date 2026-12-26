# Sentinel — Workflow

> How data and actions move through Sentinel.
> This is a **living document**: the overall picture is fixed below, but each module's exact workflow is written **during that module's pre-dev step** and corrected when the module is done (see [DEVELOPMENT.md §2](./DEVELOPMENT.md#2-module-lifecycle)).

---

## 1. The whole project in one picture

```mermaid
flowchart TD
    subgraph HOSP["🏥 Hospital systems (simulated)"]
        EHR[EHR]
        LIS[LIS]
        PACS[PACS]
        PH[Pharmacy]
        INF[Infrastructure]
    end

    HOSP -->|"HTTP + API key"| API["FastAPI Ingestion<br/>auth · tenant · validate · enrich"]
    API -->|publish| K[("Kafka<br/>events topic")]

    subgraph A["Flow A — Data pipeline"]
        K --> P["Event Processor<br/>consume · normalize · dedup"]
        P --> CH[("ClickHouse<br/>all events")]
        P -.->|failed too often| DLQ[("DLQ topic")]
        DLQ -.->|replay after fix| K
        CH --> G["Grafana<br/>trends & analytics"]
    end

    subgraph B["Flow B — Incident pipeline"]
        CH --> D["Anomaly Detection<br/>rules over time windows"]
        D --> AL["Alerts"]
        AL --> C["Correlation<br/>tenant · facility · time · dependencies"]
        C --> INC["Incident"]
        INC --> T["AI Triage<br/>summary · severity · probable cause"]
        T --> PG[("PostgreSQL<br/>incidents · alerts · config")]
        PG --> N["Notifier"]
    end

    N -->|email| TEAM["👩‍💻 Responsible IT team"]
    TEAM -->|ack / resolve via API| PG
```

**Read it as a story:**
1. Hospital systems report what is happening (**events**).
2. The API checks *who* sent it and *whether it's valid*, then drops it into Kafka.
3. **Flow A** stores every event in ClickHouse so we can see trends.
4. **Flow B** watches those events for trouble, raises **alerts**, groups related alerts into one **incident**, asks AI for a likely explanation, saves it, and tells the right team.
5. The team acknowledges and resolves the incident.

---

## 2. Module workflows

Each section below is filled in **when that module enters pre-dev**. Until then it only states what the module will add to the picture.

Status legend: `📝 Planned` · `🔍 Pre-dev` · `🚧 In progress` · `✅ Done`

---

### 00 — Project Foundation · `✅ Done`
**Adds to the picture:** nothing visible in the flow yet — the ground everything stands on (running API skeleton, Postgres, config, logs, tests).

**Trigger:** `make up`, then any HTTP request.

**Steps:**
1. Compose starts Postgres; the API waits until `pg_isready` passes.
2. `python -m sentinel_api` loads `SENTINEL_*` settings; an invalid value exits with code 1.
3. Each request gets an `X-Request-ID` (caller's, if well-formed, else a new UUID), bound to every log line.
4. `/health/live` answers without the database; `/health/ready` runs `SELECT 1` (2 s timeout).

**Data in → out:** HTTP request → JSON response + `X-Request-ID` header + one JSON `request` log line.

**Failure paths:** Postgres down → `/health/ready` is `503`, `/health/live` stays `200` (Docker does not restart the API). Unhandled error → `500` with the request ID and an `unhandled_error` log line.

---

### 01 — Multi-Tenant Foundation · `🔍 Pre-dev`
**Adds to the picture:** the *tenant* concept — every later box knows which hospital group data belongs to.

Design details → [architecture](../specs/001-multi-tenant-foundation/architecture.md) · [data model](../specs/001-multi-tenant-foundation/data-model.md) · [API contract](../specs/001-multi-tenant-foundation/contracts/api.md)

**Triggers:**
- A platform admin runs the CLI once to create the first admin key.
- An HTTP request with an `X-API-Key` header: an admin key on `/v1/admin/...`, or a tenant-read key on `/v1/tenant/...`.

**Steps — key authentication (every request):**
1. Read `X-API-Key`. Missing, or not in the form `snt_<prefix>_<secret>` → `401`.
2. Find the `api_keys` row by `prefix`. No row → `401`.
3. Compute `HMAC-SHA256(pepper, full_key)` and compare it with `key_hash` using `hmac.compare_digest`. No match → `401`.
4. `revoked_at` is set → `401`.
5. For a tenant key, load the tenant. Tenant `inactive` → `401` (the key works again if the tenant is reactivated).
6. Key kind does not match the route (a tenant-read key on an admin route) → `403`.
7. Bind `key_prefix` (never the full key) and, for tenant keys, `tenant_id` to the log context next to `request_id`.

**Steps — tenant request** (`GET /v1/tenant/me`):
1. Authentication builds a `TenantContext(tenant_id)` from the key.
2. The router reads through a `TenantRepository` bound to that `tenant_id`; every query includes `WHERE tenant_id = :tenant_id`.
3. Response: the caller's own tenant. The caller never sends a tenant ID, so it cannot ask for another tenant's data.

**Steps — admin request** (`/v1/admin/tenants/{id}/...`):
1. Authentication accepts only an `admin` key.
2. The router loads tenant `{id}`. Not found → `404`.
3. Facility, team and key work goes through the **same** `TenantRepository`, bound to `{id}`.
4. Writes run in one transaction; a unique constraint violation (slug, facility code, team name) → `409`.
5. Creating a key returns the full key **once**; only `prefix` and `key_hash` are stored.

**Steps — first admin key (CLI):**
1. `docker compose exec api python -m sentinel_api.tenants.cli create-admin-key`
2. Generates the key, stores `prefix` + `key_hash` with `kind = admin` and no tenant, and prints the key once.
3. Can be run again to add more admin keys; old ones are revoked with the revoke endpoint.

**Diagram:**
```mermaid
sequenceDiagram
    participant C as Caller
    participant A as Key auth
    participant R as Router
    participant S as TenantRepository
    participant D as Postgres
    C->>A: request + X-API-Key
    A->>D: SELECT key by prefix (+ tenant status)
    D-->>A: key_hash, kind, tenant_id, revoked_at
    alt missing / bad hash / revoked / tenant inactive
        A-->>C: 401
    else wrong kind for route
        A-->>C: 403
    else tenant-read key
        A->>R: TenantContext(tenant_id from key)
        R->>S: repository bound to context.tenant_id
    else admin key
        A->>R: admin
        R->>D: tenant {id} exists?
        R->>S: repository bound to {id}
    end
    S->>D: query ... WHERE tenant_id = :tenant_id
    D-->>S: rows of that tenant only
    S-->>C: 200 / 201 / 204
```

**Data in → out:**
- Admin: JSON body (tenant, facility, team) → row in `tenants` / `facilities` / `teams` → JSON response.
- Create key: `POST .../read-keys` → row in `api_keys` (`prefix`, `key_hash`) → response with the full key, shown once.
- Revoke: `POST /v1/admin/api-keys/{key_id}/revoke` → `revoked_at` set → `204`.
- Tenant: `X-API-Key` → `TenantContext` → that tenant's rows only.

**Failure paths:**

| Failure | Result |
|---|---|
| Key missing, malformed, unknown, wrong hash, revoked, or tenant inactive | `401`; log line has `key_prefix` and a reason, never the key |
| Valid key of the wrong kind | `403` |
| Record not found, or belongs to another tenant | `404`, so a caller never learns another tenant's record exists |
| Duplicate slug, facility code or team name | `409`; transaction rolled back |
| Invalid input (email, timezone, slug format) | `422` |
| Postgres down | `500` on data endpoints; `/health/ready` already reports `503` (Module 00) |
| `SENTINEL_API_KEY_PEPPER` missing | API refuses to start (settings validation) |
| Pepper changed | Every existing key stops working → `401`; issue new keys |

---

### 02 — Service Registry · `📝 Planned`
**Adds to the picture:** the hospital systems on the left become *registered sources* with API keys; services, owners (teams) and dependencies are known.
**Detailed workflow:** _to be written at pre-dev._

---

### 03 — Event Simulators · `📝 Planned`
**Adds to the picture:** the 🏥 hospital systems box — fake systems generating normal, failure and load events.
**Detailed workflow:** _to be written at pre-dev._

---

### 04 — Event Ingestion · `📝 Planned`
**Adds to the picture:** the *FastAPI Ingestion* box and the *Kafka* topic.
**Detailed workflow:** _to be written at pre-dev._

---

### 05 — Event Consumption · `📝 Planned`
**Adds to the picture:** the *Event Processor* reading from Kafka, plus the *DLQ* and *replay* arrows.
**Detailed workflow:** _to be written at pre-dev._

---

### 06 — Event Processing & Storage · `📝 Planned`
**Adds to the picture:** normalization and dedup in the *Event Processor*, *ClickHouse* and *Grafana* — Flow A is complete.
**Detailed workflow:** _to be written at pre-dev._

---

### 07 — Anomaly Detection · `📝 Planned`
**Adds to the picture:** *Anomaly Detection* and *Alerts* — Flow B starts.
**Detailed workflow:** _to be written at pre-dev._

---

### 08 — Incident Management · `📝 Planned`
**Adds to the picture:** the *Incident* and its lifecycle; the team's *ack / resolve* arrow.
**Detailed workflow:** _to be written at pre-dev._

---

### 09 — Alert Correlation · `📝 Planned`
**Adds to the picture:** the *Correlation* box connecting alerts to incidents.
**Detailed workflow:** _to be written at pre-dev._

---

### 10 — AI Triage · `📝 Planned`
**Adds to the picture:** the *AI Triage* box.
**Detailed workflow:** _to be written at pre-dev._

---

### 11 — Notifications · `📝 Planned`
**Adds to the picture:** the *Notifier* and the email arrow to the team — Flow B is complete.
**Detailed workflow:** _to be written at pre-dev._

---

### 12 — Observability, Reliability & Load · `📝 Planned`
**Adds to the picture:** metrics from every box into Prometheus/Grafana; proof the picture holds up under load and failure.
**Detailed workflow:** _to be written at pre-dev._

---

### 13 — AWS Deployment · `📝 Planned`
**Adds to the picture:** the same picture, running in the cloud.
**Detailed workflow:** _to be written at pre-dev._

---

### 14 — Slack & Webhook Notifications *(optional)* · `⏸️ Optional`
**Adds to the picture:** a second arrow from the *Notifier* to the team, via Slack or a webhook, alongside email.
**Detailed workflow:** _to be written at pre-dev, only if this module is picked up._

---

## 3. How to write a module's workflow section (template)

When a module enters pre-dev, replace its stub with:

```markdown
### NN — Name · `🔍 Pre-dev`
**Adds to the picture:** one sentence.

**Trigger:** what starts this flow (HTTP request, Kafka message, timer...).

**Steps:**
1. ...
2. ...

**Diagram:** (mermaid sequence or flowchart for this module only)

**Data in → out:** input shape → output shape (topic / table / response).

**Failure paths:** what happens when each step fails.
```
