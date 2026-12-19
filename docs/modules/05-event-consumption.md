# Module 05 — Event Consumption

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M2 | 04 | 06, 09, 10, 11 (all consumers) | FR-32, FR-33, NFR-05 |

**Folder:** `services/processor/` (reusable framework in `libs/sentinel_common/`)

## 1. Purpose
Build a **reusable, reliable Kafka consumer framework**: consumer groups, manual offset commits, bounded retries, a dead-letter queue and a replay tool. Every later worker that reads Kafka uses this framework, so reliability is solved once. What happens to each event (normalize, deduplicate, store) is Module 06.

## 2. What you'll learn
- **Consumer groups** and partition assignment; what a **rebalance** is.
- **Offset management**: commit *after* processing → at-least-once delivery.
- Why at-least-once + **idempotent processing** ≈ effectively-once.
- Classifying errors: **transient** (retry) vs **permanent** (DLQ).
- Retry strategies: in-place backoff vs retry topics, and their effect on ordering.
- Graceful shutdown (SIGTERM → finish current batch → commit → close).

## 3. Scope
**In**
- `sentinel_common.consumer`: a `ConsumerApp` with a pluggable `handler(batch)` and a pluggable **sink**.
- Deserialize each message and pass batches to the handler.
- Bounded retries with exponential backoff for transient errors.
- DLQ topic `sentinel.events.dlq` with headers: original topic/partition/offset, error type, message, attempt count, failed_at.
- Replay CLI: `processor replay --from-dlq [--filter error_type=...] [--since ...]`.
- Temporary sink: structured log / counter sink (real ClickHouse sink in Module 06).

**Out**
- Normalization, deduplication and ClickHouse storage (Module 06).

## 4. Design

```
poll batch (max N msgs / T ms)
  for each message:
     try: parse → collect
     except PermanentError (bad JSON, schema mismatch): → DLQ
  handler(batch) → sink.write  with retry(backoff, max_attempts)
     on exhausted retries: → DLQ each message (or pause & alert — see decisions)
  commit offsets (only now)
```

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Manual commit after sink write | Crash before commit → message re-delivered, not lost. | Auto-commit — can commit before processing → data loss. |
| Batch processing | ClickHouse wants big inserts; fewer commits. | One message at a time — slow, many tiny writes. |
| At-least-once delivery; handlers must be idempotent | Re-delivery after a crash is normal, so repeats must be harmless. | Exactly-once delivery — complex, and does not cover external databases. |
| DLQ with error metadata in headers | You can see *why* it failed and replay selectively. | Logging and dropping — silent data loss. |

**Open (resolve at pre-dev)**
- Sink down for a long time: DLQ everything, or **pause consumption** until it recovers? *(Recommendation: pause + backoff for infrastructure errors; DLQ only for message-specific errors — otherwise the DLQ fills with good data.)*
- Retry topic (`sentinel.events.retry`) or in-place retry? *(Recommendation: in-place with bounded backoff in v1; explain the ordering trade-off.)*

## 6. Deliverables
- `ConsumerApp` framework with tests.
- `processor` service in Compose (consumer group `sentinel-event-sink`).
- DLQ topic + replay CLI.

## 7. Acceptance criteria
- [ ] Two processor replicas split partitions between them (visible in Kafka UI).
- [ ] Killing a processor mid-stream (`docker kill`) → after restart, every sent event was handled at least once (compare unique `event_id`s).
- [ ] A poison message (invalid JSON published directly to Kafka) lands in DLQ with error metadata; processing of other messages continues.
- [ ] Replay sends DLQ messages back for processing; after fixing the cause they succeed.
- [ ] SIGTERM → graceful shutdown with offsets committed.

## 8. Break-it exercises
- Change the code to commit *before* the sink write, kill the process at the wrong moment, and count lost events.
- Scale processors to more replicas than partitions — what do the extra ones do?
- Make the sink fail 100% of the time — does your DLQ fill with perfectly good events? (This is why the "pause" decision matters.)

## 9. Contract for later modules
- `ConsumerApp` (with retry, DLQ, graceful shutdown) is used by every Kafka consumer: event sink (06), correlator (09), triage (10), notifier (11). It may deliver a message more than once, so **every handler must be idempotent**.
