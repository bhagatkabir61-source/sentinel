# Module 06 — Event Processing & Storage

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M3 | 05 | 07 | FR-30, FR-31, FR-34, NFR-03, NFR-06 |

**Folder:** `services/processor/` (analytics API in `services/api/`)

## 1. Purpose
**Normalize** and **deduplicate** the events consumed by Module 05, persist them in **ClickHouse**, and make them useful: trend queries, a small tenant-scoped analytics API, and Grafana dashboards. This completes **Flow A**, and gives Module 07 the data it detects anomalies on.

## 2. What you'll learn
- Why at-least-once delivery + **idempotent processing** ≈ effectively-once.
- Column-oriented storage and why it is fast for aggregations.
- ClickHouse table engines: **MergeTree**, `ReplacingMergeTree`; `ORDER BY`, `PARTITION BY`, TTL.
- Choosing a sort key from your query patterns.
- **Materialized views** for pre-aggregated rollups (e.g., per-minute stats).
- Batch inserts and insert deduplication.
- Connecting Grafana to ClickHouse.

## 3. Scope
**In**
- ClickHouse in Compose; schema files in `infra/clickhouse/`.
- `events` table + per-minute rollup (materialized view) by tenant/facility/source/service/event_type.
- Processing steps in the Module 05 `ConsumerApp` handler: normalize (e.g., lowercase service names, clamp attributes) → dedup → sink.
- Dedup on `(tenant_id, source_id, event_id)`.
- ClickHouse sink, replacing the temporary one from Module 05.
- Analytics API (tenant-read key): volume, error rate, latency percentiles, backlog — by time bucket and dimension.
- Grafana with ClickHouse datasource; dashboard "Operational overview" with tenant/facility variables.

**Out**
- Anomaly rules (Module 07). Sentinel's own health metrics (Module 12).

## 4. Design

```
batch from ConsumerApp (05) → normalize → dedup → insert into ClickHouse → commit offsets (05)
```

**Table sketch**
```sql
CREATE TABLE events (
  tenant_id LowCardinality(String),
  facility_id LowCardinality(String),
  source_id String,
  source_type LowCardinality(String),
  service LowCardinality(String),
  event_type LowCardinality(String),
  severity LowCardinality(String),
  event_id String,
  event_time DateTime64(3, 'UTC'),
  received_at DateTime64(3, 'UTC'),
  attributes String   -- JSON; frequently used numeric fields extracted below
  , latency_ms Nullable(Float64)
  , pending_jobs Nullable(UInt32)
  , is_error UInt8
) ENGINE = ReplacingMergeTree(received_at)
PARTITION BY toYYYYMM(event_time)
ORDER BY (tenant_id, facility_id, source_type, service, event_time, event_id)
TTL toDateTime(event_time) + INTERVAL 90 DAY;
```
`tenant_id` first in `ORDER BY` → every tenant-scoped query reads only that tenant's data range.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| ClickHouse for events | Billions of append-only rows, fast aggregations. | Postgres — slows down on large aggregations; TimescaleDB — fine, but ClickHouse is the PDF's choice and the stronger analytics skill. |
| Query by `event_time`, keep `received_at` | Trends reflect when things happened, not when they arrived. | Only ingestion time — late events distort trends. |
| Extract hot numeric fields to columns | Fast aggregation without JSON parsing every query. | Everything in JSON — slow. |
| Per-minute rollup MV | Detection (07) and dashboards query small tables. | Always scanning raw events. |
| Dedup as a layer, plus idempotent sink | Duplicates come from source retries *and* consumer re-delivery; both must be harmless. | Relying only on Kafka idempotent producer — it only covers producer retries. |

**Open (resolve at pre-dev)**
- **Where does exact dedup live?** Options:
  (a) bounded in-memory window per partition (fast, lost on restart — re-deliveries after restart caught by (c));
  (b) Postgres/Redis seen-set (exact, extra round-trip per batch);
  (c) ClickHouse `ReplacingMergeTree` + `insert_deduplication_token` (dedup at storage).
  *(Recommendation: (a) + (c); confirm at pre-dev.)*
- Exact counts (`ReplacingMergeTree` dedup is *eventual*: when exact counts matter, use `FINAL` or `uniqExact(event_id)`; or rely on `insert_deduplication_token` per batch).
- Rollup MV + ReplacingMergeTree interplay: MVs see duplicates before merges — decide if rollups count `uniq(event_id)` or accept tiny error.
- Retention period (proposal: 90 days raw, 1 year rollups).

## 6. Deliverables
- Schema files + migration approach for ClickHouse (simple numbered SQL files applied at startup).
- Sink, analytics API, Grafana provisioning (datasource + dashboard JSON in git).

## 7. Acceptance criteria
- [ ] Simulated events for both tenants appear in ClickHouse within 5 s (p95).
- [ ] Sending the same event twice does not change counts returned by the analytics API.
- [ ] Analytics API returns error rate / p95 latency / volume per minute for a service; tenant A's key can't read B's data.
- [ ] Grafana dashboard shows trends; switching tenant/facility variables works; a failure scenario is visible as a spike.
- [ ] ClickHouse restart → sink pauses/retries, no event loss after recovery.

## 8. Break-it exercises
- Change `ORDER BY` to start with `event_time`; compare query speed for a single-tenant query (`EXPLAIN`, `system.query_log`).
- Insert 10 duplicates, query with and without `FINAL` — explain the difference.
- Insert one row at a time instead of batches — watch ClickHouse's "too many parts" behavior.

## 9. Contract for later modules
- `events` + rollup tables are the input to anomaly detection (07).
- Analytics queries can be reused to give the AI triage (10) recent trend context.
