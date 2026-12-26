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

### 00 — Project Foundation · `🚧 In progress`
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

### 01 — Multi-Tenant Foundation · `📝 Planned`
**Adds to the picture:** the *tenant* concept — every later box knows which hospital group data belongs to.
**Detailed workflow:** _to be written at pre-dev._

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
