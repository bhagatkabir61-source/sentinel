# Module 07 — Anomaly Detection

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M4 | 06 | 08, 09 | FR-40, FR-41, NFR-04 |

**Folder:** `services/detector/`

## 1. Purpose
Turn raw events into **alerts**: Sentinel's judgement that something is abnormal. Start with deterministic, explainable **threshold rules over time windows**, manage alert lifecycle (firing → resolved), and publish alert changes reliably using a **transactional outbox**. This starts **Flow B**.

## 2. What you'll learn
- Window-based detection: "metric over last N minutes compared to threshold".
- Alert **state machines** and avoiding alert storms (hysteresis, "for" duration).
- The **transactional outbox** pattern: write business data + "message to publish" in one DB transaction; a relay publishes later.
- Why the "dual write" problem (DB + Kafka separately) loses or duplicates messages.

## 3. Scope
**In**
- Rule model (config file first, DB later if needed): metric query, condition, window, `for` duration, severity, labels.
- `detector` worker: every N seconds, evaluates rules per (tenant, facility, service) against ClickHouse rollups.
- Postgres tables: `alerts`, `outbox`.
- Alert lifecycle: `firing` (created once), `still firing` (updates `last_seen_at`), `resolved` (condition clear for M minutes).
- Outbox relay: reads unpublished outbox rows → publishes to `sentinel.alerts` → marks published.
- Tenant-read API: list alerts.

**Out**
- Grouping alerts into incidents (Module 09). Statistical/ML detection (later enhancement).

## 4. Design

**Initial rules**
| Rule | Condition | Window / for |
|---|---|---|
| `lis.processing_delay` | avg `average_processing_time_ms` > 10,000 | 5 min / 2 min |
| `lis.backlog_growing` | `pending_jobs` > 300 and increasing | 5 min / 3 min |
| `ehr.error_rate` | errors / requests > 5% | 5 min / 2 min |
| `ehr.latency_p95` | p95 latency > 2,000 ms | 5 min / 2 min |
| `pacs.upload_failures` | failure ratio > 10% | 5 min / 2 min |
| `pharmacy.unavailable` | availability events = down | 1 min / 1 min |
| `infra.db_connections` | used / max > 90% | 2 min / 1 min |
| `source.silent` | no events from an active source | 5 min |

**Alert identity (fingerprint):** `hash(tenant_id, facility_id, service, rule_id)` — one open alert per fingerprint.

```
alerts(id, tenant_id, facility_id, source_id, service, rule_id, fingerprint,
       severity, status[firing|resolved], value, threshold,
       started_at, last_seen_at, resolved_at, labels JSONB)
       UNIQUE(fingerprint) WHERE status='firing'
outbox(id, aggregate_type, aggregate_id, event_type, payload JSONB,
       created_at, published_at NULL)
```

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Detect by querying ClickHouse on a schedule | Windows are SQL aggregations; state lives in the DB, survives restarts; reuses Module 06. | Stateful stream consumer with in-memory windows — more to build, state lost on restart. (Revisit if detection latency is too high.) |
| Rules first, statistics later | Explainable, testable against scenarios. | Z-score/EWMA from day one — harder to debug without a baseline. |
| Fingerprint + partial unique index | DB guarantees one firing alert per condition, even with races. | App-level checks only. |
| Transactional outbox | Alert row and "publish alert" message commit together — no lost or phantom messages. | Write DB, then publish to Kafka — crash in between loses the message. |

**Open (resolve at pre-dev)**
- Evaluation interval (proposal: 30 s) and how that affects NFR-04.
- Rules in YAML file vs DB table per tenant (proposal: YAML defaults in v1, per-tenant overrides later).
- Outbox relay: polling (`SELECT … FOR UPDATE SKIP LOCKED`) vs Postgres `LISTEN/NOTIFY` (proposal: polling — simpler, robust).

## 6. Deliverables
- `detector` service, rule definitions, alerts + outbox migrations, outbox relay, alerts API.

## 7. Acceptance criteria
- [ ] Normal-mode simulation for 15 minutes produces **zero** alerts.
- [ ] LIS cascade scenario produces `lis.processing_delay` and `ehr.error_rate` alerts within 2 minutes of failure start.
- [ ] A condition that stays bad for 10 minutes produces **one** alert (updated), not 20.
- [ ] When the scenario returns to normal, alerts become `resolved`.
- [ ] Every alert change appears on `sentinel.alerts` exactly once per outbox row; killing the relay mid-run loses nothing.
- [ ] Stopping a simulator triggers `source.silent`.

## 8. Break-it exercises
- Implement the naive "insert alert, then publish to Kafka" and kill the process between the two steps. What's lost? Now do it with the outbox.
- Lower a threshold until normal traffic triggers it — feel alert fatigue, and tune.
- Run two detector replicas — do you get duplicate alerts? What prevents it?

## 9. Contract for later modules
- `sentinel.alerts` topic carries alert `firing`/`updated`/`resolved` messages — input to correlation (09).
- The outbox table + relay are reused for incident notifications (11).
