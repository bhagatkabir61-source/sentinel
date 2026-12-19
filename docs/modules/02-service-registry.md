# Module 02 — Service Registry

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M1 | 01 | 03, 04, 07, 09, 11 | FR-04, FR-05, FR-06 |

**Folder:** `services/api/src/sentinel_api/registry/`

## 1. Purpose
Keep a list of each hospital's systems: what they are, who looks after them, and which ones depend on each other.

Later, this lets Sentinel say "the EHR errors are probably caused by the lab system" instead of only "both failed at the same time".

**Four words to know**

| Word | Meaning | Example |
|---|---|---|
| **Source** | A hospital system that sends events | Apollo Kolkata's lab system (LIS) |
| **Service** | One part inside a source | `lab-result-processor` |
| **Owner** | The team that fixes a service | Lab Systems Team |
| **Dependency** | One service needs another to work | `ehr-results-view` needs `lab-result-processor` |

## 2. What you'll learn
- Storing a map of connected things (a **graph**) in normal database tables.
- Managing API keys: create, show once, replace, cancel.
- Writing a seed script that fills the database with sample data.
- Rejecting bad connections, such as a service that depends on itself.

## 3. What we build

| Part | What it does |
|---|---|
| **Admin API** | Add sources, services and dependencies; create, replace and cancel source keys |
| **Tenant API** | A hospital sees its own sources, services and dependency map |
| **`make seed`** | Creates two sample hospitals with facilities, teams, sources, services and dependencies, and saves their source keys in a local file that git ignores |

**Not in this module:** receiving events (Module 04).

## 4. Design

**Tables**

| Table | Columns | Rule |
|---|---|---|
| `sources` | `id`, `tenant_id`, `facility_id`, `type`, `name`, `status`, `created_at` | `type` is `EHR`, `LIS`, `PACS`, `PHARMACY` or `INFRA` |
| `services` | `id`, `tenant_id`, `source_id`, `name`, `owner_team_id`, `criticality`, `created_at` | `criticality` is `low`, `medium` or `high`; name is unique within a source |
| `service_dependencies` | `tenant_id`, `service_id`, `depends_on_service_id` | Each pair is stored once |

Source keys go in the `api_keys` table from Module 01, with `kind = source`.

**Example dependency map** (Hospital Group A, Facility 1)

An arrow means "is needed by".

```mermaid
flowchart LR
    db[(infra: db-primary)] --> lis[LIS: lab-result-processor]
    db --> ehr[EHR: ehr-api]
    lis --> ehrres[EHR: ehr-results-view]
    pacs[PACS: image-ingest] --> ehrimg[EHR: ehr-imaging-view]
    db --> ph[Pharmacy: order-processor]
    ehr --> ph
```

If `db-primary` fails, everything it leads to may fail too: the lab system, the EHR and the pharmacy. The imaging services are not affected.

**Replacing a key without downtime**
1. Create a new key. The old one still works.
2. The hospital switches to the new key.
3. Cancel the old key.

## 5. Key decisions

**Decided**

| Decision | Why | Rejected alternative |
|---|---|---|
| Each source belongs to one facility | The key alone tells us where an event came from. | Read the facility from the event — can be faked. |
| Each service stores its owner team | Finding whom to notify is a simple lookup. | A separate rules engine — too much for v1. |
| Dependencies are stored in a normal table | Postgres can handle a small map. | A graph database — one more tool to learn and run. |
| Accept events from unknown services, but flag them | Hospitals add services before telling us. | Reject them — we would lose data. |

**To decide before coding**
- Can a service depend on one in another facility, such as a shared database? *(Recommendation: yes, but only within the same tenant.)*
- Should unknown services be registered automatically, or only flagged? *(Decide in Module 04/06.)*

## 6. Done when
- [ ] `make seed` on an empty database creates both hospitals and their dependency maps. A has all five source types; B has all except PACS.
- [ ] A source key leads to exactly one tenant, facility and source.
- [ ] After replacing a key, both keys work until the old one is cancelled; then the old one fails.
- [ ] These dependencies are rejected with `422`: between two tenants, on itself, or in a circle (A needs B, B needs A).
- [ ] A hospital sees only its own dependency map.

## 7. Break-it exercises
- Try to connect a Hospital A service to a Hospital B service. What stops it: the API, the database or both?
- Write one SQL query that finds everything affected when `db-primary` fails. Module 09 is built around this query.

## 8. What later modules reuse

| What | Used by |
|---|---|
| `resolve_source_key(key)`, which returns a `SourceContext` with `tenant_id`, `facility_id`, `source_id` and `source_type` | Ingestion (04) |
| Service → owner team lookup | AI triage (10), notifications (11) |
| Dependency map queries | Alert correlation (09) |
| Sample data from `make seed` | Simulators (03) and end-to-end tests |
