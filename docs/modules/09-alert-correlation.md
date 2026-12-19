# Module 09 — Alert Correlation

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M4 | 08 (and 02's dependency map) | 10, 11 | FR-42, NFR-04, NFR-06 |

**Folder:** `services/correlator/`

## 1. Purpose
Turn many alerts into **few incidents**. When an alert fires, decide: does it belong to an existing open incident, or does it start a new one? Use tenant, facility, time window and — most importantly — the **service dependency map**, so a cascade (DB → LIS → EHR) becomes one incident with the upstream service flagged as the likely origin.

## 2. What you'll learn
- Deterministic correlation rules and their trade-offs (too eager = unrelated things merged; too strict = alert storm).
- Graph traversal (upstream/downstream) via recursive SQL.
- Concurrency in consumers: two alerts for the same cascade arriving at the same time.
- Measuring correlation quality against **ground truth** (scenario `expected` blocks).

## 3. Scope
**In**
- `correlator` worker consuming `sentinel.alerts` (via Module 05 `ConsumerApp`).
- Correlation rules v1 (below).
- Marking `root_candidate` vs `symptom` on linked alerts using the dependency graph.
- Handling alert `resolved` messages (timeline note on the incident).
- Scenario test harness: run scenario → compare incidents created with `expected`.

**Out**
- Embedding / text-similarity correlation (later enhancement). AI reasoning (10).

## 4. Design

**Rules v1** — a new firing alert `a` joins open incident `i` if **all** hold:
1. Same `tenant_id` (always — hard rule).
2. `i` was active (opened or had an alert) within the last **W** minutes (proposal: 15).
3. **Related** by at least one of:
   - same `service` as an alert in `i`, or
   - `a.service` is **upstream or downstream** (within K hops) of a service in `i`, or
   - same `facility_id` **and** same `source_type`.

If several incidents match → choose the one with the closest dependency relationship, then most recent.
If none match → create a new incident.

**Root candidate:** the alert whose service is furthest **upstream** among the incident's services (ties → earliest `started_at`).

**Concurrency:** partition `sentinel.alerts` by `tenant_id` so one tenant's alerts are processed in order by one consumer; plus a Postgres advisory lock per tenant during correlation.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Dependency-aware rules | Explains cascades — the core value of Sentinel. | Time window only — groups unrelated failures that happen together. |
| Deterministic first | Explainable and testable with scenarios. | Embeddings first — opaque, hard to debug (PDF also defers it). |
| Partition alerts by tenant | Ordered processing per tenant avoids two consumers creating twin incidents. | Random partitioning — race conditions. |

**Open (resolve at pre-dev)**
- Values of W (window) and K (hops). Tune using scenarios.
- Should correlation ever **merge** two existing incidents (if a later alert links them)? *(Recommendation: not in v1; add a timeline note "possibly related to #X".)*

## 6. Deliverables
- `correlator` service, rules module (pure functions, heavily unit tested), scenario harness.

## 7. Acceptance criteria
- [ ] LIS cascade scenario → **1** incident containing both alerts, with `lab-result-processor` as root candidate.
- [ ] DB connection exhaustion scenario → **1** incident with `db-primary` as root candidate and multiple symptom alerts.
- [ ] Two unrelated failures in different facilities at the same time → **2** incidents.
- [ ] Alerts from tenant A never join tenant B's incident (test).
- [ ] Re-delivered alert message does not attach the alert twice.
- [ ] Scenario harness reports pass/fail for all scenarios.

## 8. Break-it exercises
- Set W = 60 min — watch unrelated incidents merge. Set W = 1 min — watch the cascade split. Write down the trade-off.
- Remove the per-tenant lock and fire two related alerts simultaneously — do you get two incidents?

## 9. Contract for later modules
- Incidents now open automatically with linked alerts and a root candidate → triage (10) has structured input.
