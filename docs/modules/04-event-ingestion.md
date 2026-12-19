# Module 04 — Event Ingestion

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M2 | 03 | 05 | FR-20 … FR-26, NFR-02 |

**Folder:** `services/api/src/sentinel_api/ingestion/`

## 1. Purpose
Build the **front door**: an HTTP API that accepts events from sources, proves who they are, validates and enriches events, and publishes them to Kafka — acknowledging only after Kafka confirms. This is where Kafka enters the project.

## 2. What you'll learn
- Kafka fundamentals: **topics, partitions, keys, offsets, replication, acks**.
- Producer reliability: `acks=all`, **idempotent producer**, delivery callbacks, batching (`linger.ms`).
- How the **partition key** decides ordering and parallelism.
- Bridging a sync C-based client (`confluent-kafka`) into async FastAPI.
- Rate limiting (token bucket) and payload limits.
- Why an API sits in front of Kafka (see REQUIREMENT / PDF §5).

## 3. Scope
**In**
- Kafka (KRaft, single broker locally) + Kafka UI in Compose.
- Topic `sentinel.events.raw` (e.g., 6 partitions locally).
- `POST /v1/events` (single) and `POST /v1/events:batch` (up to N events).
- Source-key auth → `SourceContext`; enrichment → `EnrichedEventV1`.
- Validation rules: schema, max payload size, timestamp bounds (too old / too far in future).
- Per-source token-bucket rate limiter (in-process).
- Kafka producer wrapper in `sentinel_common.kafka`.
- Simulators switched to `--output http`.

**Out**
- Consuming events (Module 05).

## 4. Design

**Request flow**
```
source → POST /v1/events (X-API-Key)
  1. auth: key prefix lookup → hash compare → SourceContext (or 401)
  2. rate limit: per source_id (or 429 + Retry-After)
  3. validate: SourceEventV1 + size + timestamp bounds (or 422 with reasons)
  4. enrich: + tenant_id, facility_id, source_id, source_type, received_at, ingest_id
  5. produce: topic=sentinel.events.raw, key=f"{tenant_id}:{source_id}", value=JSON
  6. await delivery report → 202 Accepted   (Kafka error/timeout → 503, client retries)
```

**Batch semantics:** validate each event; return per-event results (accepted / rejected with reason). Valid events are published even if some are rejected.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Ack (202) only after broker confirms | Client knows "accepted" means durable; otherwise client retries. | Fire-and-forget — fast but silently loses events. |
| `acks=all` + idempotent producer | No loss on broker failover; producer retries don't create duplicates in Kafka. | `acks=1` — can lose data on leader failure. |
| Key = `tenant_id:source_id` | Events from one source stay ordered in one partition; load spreads across sources. | Key = tenant only — one big hospital becomes a hot partition. No key — no ordering. |
| `confluent-kafka` | Most reliable Python client; librdkafka is the industry reference. | `aiokafka` — native async but less battle-tested; `kafka-python` — poorly maintained. |
| In-process rate limiter | No new infra; good enough with one API replica. | Redis — add when running multiple API replicas (noted for Module 13). |
| JSON on the wire | Readable while learning; Pydantic validates. | Avro + Schema Registry — more infra. |

**Open (resolve at pre-dev)**
- Exact timestamp bounds (proposal: reject older than 24 h or more than 5 min in the future).
- How to bridge `confluent-kafka` delivery callbacks to `await` (proposal: background poll thread + `asyncio.Future` per message).

## 6. Deliverables
- Ingestion router, auth dependency, rate limiter, producer wrapper.
- Compose: `kafka`, `kafka-ui`, topic creation on startup.
- Simulators sending over HTTP for both tenants.

## 7. Acceptance criteria
- [ ] Valid event → `202`, visible in Kafka UI with correct key and enriched fields.
- [ ] Missing/invalid/revoked key → `401`. Malformed event → `422` with field-level reasons.
- [ ] A payload containing `"tenant_id": "<other tenant>"` is ignored/rejected; the stored tenant always matches the key.
- [ ] With Kafka stopped, the API returns `503` (not `202`) and recovers automatically when Kafka returns.
- [ ] Exceeding the source rate limit returns `429`.
- [ ] Events from one source land in one partition, in order.
- [ ] Rough local measurement of p95 latency recorded (formal load test in Module 12).

## 8. Break-it exercises
- Stop Kafka mid-simulation. What do simulators see? Does anything get lost? (It shouldn't — simulators retry on 503.)
- Change `acks` to `0`, kill the broker, count lost events. Then explain why we use `acks=all`.
- Make all events use the same key — watch one partition fill while the others sit idle in Kafka UI.

## 9. Contract for later modules
- Topic `sentinel.events.raw` contains only valid `EnrichedEventV1` JSON, keyed `tenant_id:source_id`.
- `sentinel_common.kafka` producer helper reused by DLQ/retry (05), outbox relay (07, 11).
