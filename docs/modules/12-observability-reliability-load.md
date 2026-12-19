# Module 12 — Observability, Reliability & Load

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M5 | 11 (all services exist) | 13 | FR-70, FR-72, NFR-01 … NFR-06, NFR-09 |

## 1. Purpose
Prove the system works **under load and under failure**, and make it **observable**: every service exposes metrics, Grafana shows Sentinel's own health, failure-injection tests verify the reliability claims made by earlier modules, and a load-test report measures the NFR targets.

## 2. What you'll learn
- Metric types (counter, gauge, histogram) and the **RED** (rate, errors, duration) / **USE** methods.
- **Consumer lag** — the single most important health signal of a Kafka pipeline.
- Prometheus scraping and alert rules for Sentinel itself.
- Designing load tests and reading the results (throughput vs latency curves, bottlenecks).
- Chaos-style failure testing.

## 3. Scope
**In**
- `prometheus-client` metrics in every service: requests, latency histograms, events produced/consumed, DLQ count, retries, outbox backlog, LLM calls/latency/cost, notifications sent/failed.
- Consumer lag metric (per group/partition).
- Prometheus + Grafana "Sentinel health" dashboard (provisioned from git).
- Prometheus alert rules for Sentinel itself (e.g., lag growing, DLQ non-empty, outbox backlog, ingestion 5xx).
- Failure test suite (scripted): kill consumer, stop Kafka, stop ClickHouse, stop Postgres, LLM down, SMTP server down — each with expected outcome.
- Locust load tests (ingestion) + simulator load mode; load test report in `docs/reports/`.

**Out**
- Distributed tracing (OpenTelemetry) — optional enhancement if time allows.

## 4. Design
**Failure test matrix (each must pass)**
| Failure | Expected |
|---|---|
| Kill processor during load | No loss, no double count after restart |
| Kafka down 60 s | Ingestion 503s, simulators retry, no loss after recovery |
| ClickHouse down 60 s | Sink pauses, lag grows then drains, no loss |
| Postgres down 60 s | Detector/correlator retry; outbox catches up; no duplicate incidents |
| LLM unreachable | Fallback triage, notifications still sent |
| SMTP server (Mailpit/SES) failing | Retries, delivery log shows failures, no duplicate emails after recovery |

**Load test plan:** step load 250 → 500 → 1,000 → 2,000 events/s, 5 min each; record API p50/p95/p99, error rate, consumer lag, ClickHouse insert rate, CPU/memory per container. Identify the first bottleneck.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Prometheus + Grafana | Standard, free, Grafana already in the stack. | Hosted APM — cost, less learning. |
| Locust | Python, same language as the project. | k6 (JS) — fine, but another language. |
| Failure tests as scripts with assertions | Repeatable proof, not one-off demos. | Manual "I tried it once". |

**Open (resolve at pre-dev)**
- Where to get consumer lag: compute in our consumers vs run `kafka-exporter`. *(Recommendation: kafka-exporter — standard and accurate.)*
- Revise NFR targets after first measurements.

## 6. Deliverables
- Metrics in all services, Prometheus config, dashboards, alert rules, failure test scripts, load test scripts, `docs/reports/load-test-v1.md`.

## 7. Acceptance criteria
- [ ] Every service's `/metrics` is scraped; Sentinel health dashboard shows all key signals.
- [ ] All rows of the failure matrix pass.
- [ ] Load test report shows results against NFR-01..03 and names the bottleneck.
- [ ] A Sentinel self-alert fires when consumer lag grows continuously for 5 minutes.

## 8. Break-it exercises
- Find the max throughput, then double partitions and processors — does it scale? Why / why not?
- Make ClickHouse slow (CPU limit in Compose) — which metric warns you first?

## 9. Contract for later modules
- Dashboards, alerts and failure tests are re-run on AWS (13).
