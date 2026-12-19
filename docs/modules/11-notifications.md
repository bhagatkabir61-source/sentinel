# Module 11 — Notifications (Email)

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 📝 Planned | M5 | 10 (and 01 teams, 02 ownership, 07 outbox) | 12, 14 (optional) | FR-60 … FR-63, NFR-04 |

**Folder:** `services/notifier/`

## 1. Purpose
Tell the **right team**, **once**, **reliably** — by **email**. Route each incident to the team that owns its root-candidate service and send a clear email with the incident, affected services, severity and the (labelled) AI suggestion. Follow-up updates (triage, severity change, resolved) go into the **same email thread**. This completes **Flow B**.

Email is the **only** channel in v1. The sending code sits behind a small `NotificationChannel` interface so that Slack and webhooks (optional [Module 14](./14-optional-slack-webhooks.md)) can be added later without touching routing, idempotency or the outbox.

## 2. What you'll learn
- How email sending actually works: **SMTP**, TLS (STARTTLS), authentication, MIME multipart (plain text + HTML).
- Email headers that matter: `Message-ID`, `In-Reply-To`, `References` (threading), `From`/`Reply-To`.
- Routing logic from ownership data.
- Reliable delivery to an external system: retries with backoff, idempotency keys, delivery log.
- Testing email without sending real mail (Mailpit).
- Message design for on-call humans: what helps at 3 a.m.

## 3. Scope
**In**
- `notifier` worker consuming incident outbox messages (`incident.opened`, `incident.triaged`, `incident.severity_raised`, `incident.resolved`).
- Routing: owner team of root-candidate service → team's `notification_emails`; fallback to a tenant default team.
- Email rendering with **Jinja2** templates: plain-text + HTML parts; AI section clearly labelled "Suggested (AI) — verify before acting" or "Rule-based summary".
- Sending via SMTP (Python `smtplib` + `email.message.EmailMessage`); config: host, port, TLS mode, username, password, from-address.
- **Threading:** first email gets a deterministic `Message-ID` (`<incident-{id}@sentinel.local>`); updates set `In-Reply-To` / `References` to it, so mail clients show one conversation per incident.
- `notifications` table: delivery log with idempotency key `(incident_id, change_kind, version, channel)`, channel = `email`, recipients, status, attempts, last error.
- Retries with exponential backoff for transient SMTP errors (4xx, connection failures); permanent failures (5xx, e.g. invalid recipient) recorded, not retried forever.
- **Mailpit** container in Compose for local development and tests.
- `NotificationChannel` interface (`send(notification) -> DeliveryResult`) with one implementation: `EmailChannel`.

**Out**
- Slack and webhooks → optional [Module 14](./14-optional-slack-webhooks.md).
- Paging/escalation policies, on-call schedules (later enhancement).
- Acknowledging incidents by replying to the email (later enhancement).

## 4. Design
```
outbox (incident.*) ──relay──► sentinel.incidents topic ──► notifier
   notifier: build idempotency key → already sent? skip
            → route (team → email addresses)
            → render (Jinja2: subject, text, html)
            → EmailChannel.send() via SMTP (retry/backoff)
            → record result in notifications table
```

**Email shape (example)**
```
From:     Sentinel Alerts <alerts@sentinel.local>
To:       lab-oncall@apollo.example
Subject:  [Sentinel][HIGH][Apollo-Kolkata] Lab results delayed — INC-2026-0142
Message-ID: <incident-6f1c…@sentinel.local>

Incident INC-2026-0142 opened at 08:35 UTC
Facility: Apollo-Kolkata   Severity: high   Status: open
Probable origin (rule-based): lab-result-processor (LIS)
Affected: lab-result-processor, ehr-results-view
Alerts:
  - lis.processing_delay  avg 12,000 ms > 10,000 ms since 08:30
  - ehr.error_rate        31% > 5% since 08:31
Next: GET /v1/incidents/6f1c…  (acknowledge / resolve via API)
```

**Noise control:** email on open, on triage completion (reply in thread), on severity increase, on resolve. **Not** for each new symptom alert.

**Local dev:** notifier → Mailpit (`smtp://mailpit:1025`); open `http://localhost:8025` to see every email. Tests query Mailpit's HTTP API to assert what was sent.

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Email as the only v1 channel | Every hospital team already has email; no workspace/app setup; universal. | Slack in v1 — moved to optional Module 14. |
| Plain SMTP with stdlib `smtplib` | Standard protocol; works with Mailpit locally and Amazon SES in AWS with only config changes; no extra dependency. | Provider SDK (SES API, SendGrid) — locks code to one provider. `aiosmtplib` — async not needed in a consumer worker. |
| Jinja2 templates, text + HTML | Readable in any client; templates out of Python code. | f-strings in code — hard to maintain; HTML-only — poor in some clients. |
| Deterministic `Message-ID` + threading headers | One thread per incident = less inbox noise; helps dedup on the receiving side too. | Independent emails per update. |
| Triggered by outbox (from Module 08) | Incident saved ⇒ email eventually sent; never for a rolled-back change. | Notifier polling incidents — misses or repeats changes. |
| Idempotency key + delivery log | Kafka re-delivery or retries don't spam the team. | Trusting at-most-once — notifications lost. |
| `NotificationChannel` interface | Slack (or anything else) can be added later as another implementation. | Email code mixed into routing — Slack would need a rewrite. |
| SMTP credentials treated as secrets | They allow sending mail as Sentinel. | Hard-coded / logged credentials. |

**Open (resolve at pre-dev)**
- Wait for triage before the first email, or send immediately and reply in-thread with the AI suggestion? *(Recommendation: send immediately with the rule-based summary; AI suggestion as a threaded reply — speed beats polish for on-call.)*
- Send one email to all team addresses (To: list) or one per address? *(Recommendation: one email, all team addresses in `To`.)*

## 6. Deliverables
- `notifier` service, `NotificationChannel` interface + `EmailChannel`, routing, Jinja2 templates, delivery log + API, Mailpit in Compose.

## 7. Acceptance criteria
- [ ] LIS cascade scenario → exactly **one** "incident opened" email to the Lab Systems team addresses (checked via Mailpit API), then one threaded triage update.
- [ ] Re-delivering the same outbox message does not send a second email.
- [ ] Mailpit stopped (or returning errors) → retried with backoff; persistent failure recorded and visible via API; after recovery, exactly one email arrives.
- [ ] Resolve via API → "resolved" email sent in the same thread.
- [ ] Emails contain no secrets and only operational metadata; AI content is clearly labelled.
- [ ] End-to-end: failure start → email within NFR-04 targets.

## 8. Break-it exercises
- Stop Mailpit for 2 minutes during a scenario, then start it — count emails received (should be exactly the expected number).
- Kill the notifier *after* SMTP accepted the email but *before* recording success. What happens on restart? Where does the idempotency key help, and where does it *not*? (Discuss: SMTP isn't transactional; the deterministic `Message-ID` lets receiving systems spot the duplicate.)
- Send to an invalid address format — is it rejected at team creation (Module 01) or at send time? Which is better?

## 9. Contract for later modules
- Delivery log and notification metrics feed observability (12).
- SMTP config is switched to Amazon SES in AWS (13).
- `NotificationChannel` interface is where Slack and webhooks plug in (optional 14).
