# Module 08 — Incident Management

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M4 | 07 | 09, 10, 11 | FR-43, FR-44, FR-45 |

**Folder:** `services/api/src/sentinel_api/incidents/`

## 1. Purpose
Model the **incident**: the thing a human works on. Define its lifecycle, its link to alerts, its owner, and a full **timeline** of what happened to it — plus a tenant-scoped API to manage it. Correlation (09) will create incidents automatically; this module makes sure there is a solid, correct model for it to create.

## 2. What you'll learn
- Modeling a **state machine** in a database and enforcing valid transitions.
- Append-only **timeline / audit log** design.
- Optimistic concurrency (version column) to avoid lost updates.
- Designing filterable, paginated list APIs.

## 3. Scope
**In**
- Tables: `incidents`, `incident_alerts` (link), `incident_timeline`.
- Lifecycle: `open → acknowledged → resolved`, `resolved → open` (reopen). Invalid transitions rejected.
- Service-layer functions (used by API now and correlator later): `create_incident`, `attach_alert`, `acknowledge`, `assign`, `resolve`, `reopen`.
- Every state-changing function writes a timeline entry **and** an outbox row (`incident.opened`, `incident.updated`, ...) in the same transaction.
- Tenant-read API: list (filter by status, severity, facility, time; cursor pagination), get detail (with alerts + timeline), acknowledge, assign team, resolve with note.
- Manual incident creation endpoint (useful for testing before 09 exists).

**Out**
- Automatic grouping (09). AI fields are added in 10, but the columns can be reserved now.

## 4. Design
```
incidents(id, tenant_id, facility_id NULL, title, status, severity,
          owner_team_id NULL, primary_service, opened_at, acknowledged_at,
          resolved_at, version, created_by[system|api], ai_triage JSONB NULL)
incident_alerts(incident_id, alert_id, tenant_id, linked_at, role[root_candidate|symptom])
incident_timeline(id, incident_id, tenant_id, at, actor, kind, data JSONB)
```

```mermaid
stateDiagram-v2
    [*] --> open
    open --> acknowledged
    open --> resolved
    acknowledged --> resolved
    resolved --> open : reopen
```

**Severity:** initially the max severity of linked alerts; may later be *suggested* differently by AI (10), but the suggestion is stored separately and only applied by a human or explicit rule.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Incident module before correlation | Correlation needs a stable model and service functions to call. | PDF order (correlation first) — would build the model twice. |
| Service-layer functions shared by API and workers | One place enforces transitions, timeline and outbox. | Workers writing SQL directly — rules bypassed. |
| Outbox row on each state change | Notifications (11) get reliable triggers for free. | Notifier polling incidents table — misses intermediate changes. |
| Optimistic locking (`version`) | Correlator and humans may update the same incident concurrently. | Last-write-wins — silent lost updates. |

**Open (resolve at pre-dev)**
- Should an incident auto-resolve when all its alerts resolve? *(Recommendation: no — mark "all alerts resolved" in the timeline and let a human resolve; auto-resolve can be a per-tenant option later.)*
- Who is the `actor` without user management? *(Recommendation: `api-key:<prefix>` or `system:<worker>`.)*

## 6. Deliverables
- Migrations, service layer, incident API, tests for every transition.

## 7. Acceptance criteria
- [ ] Create → acknowledge → resolve → reopen works via API; invalid transitions return `409`.
- [ ] Every change appears in the timeline with actor and time.
- [ ] Concurrent update with a stale `version` returns `409` instead of overwriting.
- [ ] Each state change creates exactly one outbox row.
- [ ] List API filters and paginates; tenant isolation tests cover every endpoint.

## 8. Break-it exercises
- Send two acknowledges at the same time — what happens with and without the `version` check?
- Try to resolve a resolved incident — what should the API say, and why `409` and not `400`?

## 9. Contract for later modules
- `create_incident`, `attach_alert`, etc. are called by the correlator (09).
- `ai_triage` column filled by triage (10).
- `incident.*` outbox messages consumed by triage (10) and notifier (11).
