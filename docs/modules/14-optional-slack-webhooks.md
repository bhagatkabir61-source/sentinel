# Module 14 — Slack & Webhook Notifications *(optional)*

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| ⏸️ Optional — only after v1 (Modules 00–13) is Done | M6 (optional) | 11 (notification channel interface), 13 | — | FR-64 |

> **Not part of v1.** Email ([Module 11](./11-notifications.md)) is the required notification channel. Pick this module up only after everything else is complete.

**Folder:** `services/notifier/`

## 1. Purpose
Add **Slack** and generic **webhooks** as extra notification channels, alongside email, by implementing the `NotificationChannel` interface from Module 11. Routing, idempotency, outbox and delivery log stay unchanged, which also proves that Module 11's design was extensible.

## 2. What you'll learn
- Slack incoming webhooks and Block Kit message formatting.
- Designing outgoing webhooks: versioned payloads, signatures, delivery IDs.
- Adding a feature through an existing interface instead of modifying core logic (open/closed principle in practice).
- Respecting a third-party API's rate limits (`429` + `Retry-After`).
- Calling user-supplied URLs safely (SSRF protection).

## 3. Scope
**In**
- `teams` get optional `slack_webhook_url` and `webhook_url` columns (secrets: never logged or returned in full).
- `SlackChannel` and `WebhookChannel` implementing `NotificationChannel`; per-team channel selection.
- Slack Block Kit templates; AI section labelled the same way as in email.
- Generic webhook: versioned JSON payload with a `delivery_id` that stays the same across retries, so receivers can ignore duplicates.
- Retries for timeouts, `429` and `5xx`; other `4xx` recorded as permanent failures.
- Fake receiver container for tests.

**Out**
- Full Slack app/bot with OAuth; two-way actions (acknowledge from Slack).

**No threads:** Slack incoming webhooks cannot reply in a thread, so each update is a short new message carrying the same incident ID.

## 4. Key decisions (draft)
| Decision | Why | Rejected alternative |
|---|---|---|
| Incoming webhooks | Simplest integration, one URL per channel. | Slack app/bot — OAuth, scopes, much larger scope. |
| Reuse Module 11 pipeline | No duplicated reliability logic. | Separate Slack notifier service. |

**Open (resolve at pre-dev)**
- How are the URLs stored? *(Recommendation: encrypted with a key from the environment; they must be read back to send, so hashing is not possible.)*
- Sign generic webhooks? *(Recommendation: yes, HMAC-SHA256 over timestamp + body with a per-team secret.)*
- How to block webhook URLs that point at internal addresses? *(Recommendation: HTTPS only, reject private IP ranges when sending, do not follow redirects; explicit exception for the local fake receiver.)*

## 5. Acceptance criteria
- [ ] A team configured with `email` + `slack` gets both an email and exactly one Slack message for the LIS cascade scenario.
- [ ] A team configured with `email` only gets no Slack message or webhook call.
- [ ] Re-delivery does not produce duplicate messages; `429` responses are retried after `Retry-After`.
- [ ] If one channel fails, only that channel is retried.
- [ ] Webhook URLs never appear in logs or API responses.
- [ ] No changes were required in routing, outbox or idempotency code (only new channel implementations + config).
