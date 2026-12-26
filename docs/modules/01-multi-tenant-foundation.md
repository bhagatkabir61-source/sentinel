# Module 01 — Multi-Tenant Foundation

| Status | Milestone | Builds on | Enables | Requirements |
|---|---|---|---|---|
| 🔍 Pre-dev | M1 | 00 | 02 and every tenant-aware module | FR-01, FR-02, FR-03, FR-07, NFR-07 |

**Folder:** `services/api/src/sentinel_api/tenants/`

## 1. Purpose
Represent healthcare organizations (**tenants**), their **facilities** and their **teams**, and establish the **tenant-isolation pattern** that every later API and query must follow. Getting this right early means isolation is a habit, not a retrofit.

## 2. What you'll learn
- Relational modeling with SQLAlchemy 2.0 (typed `Mapped[...]` models, relationships).
- Schema migrations with **Alembic** (autogenerate, review, upgrade/downgrade).
- Multi-tenant data access: shared tables + `tenant_id` column + enforced filtering.
- API-key authentication for admin vs tenant-scoped access.
- Integration testing against a real Postgres with **Testcontainers**.

## 3. Scope
**In**
- Tables: `tenants`, `facilities`, `teams`, `api_keys` (admin + tenant-read keys).
- Admin API (requires admin key): create/list/get/update/deactivate tenants; create/list/update facilities and teams (no delete in v1); revoke keys.
- Tenant-read key: an API key bound to one tenant, used later to read incidents/alerts/analytics.
- `TenantContext` dependency: resolves the caller's tenant from the key; a shared repository helper that **always** filters by `tenant_id`.
- Cross-tenant isolation test suite (reused and extended by later modules).

**Out**
- Sources and source keys (Module 02).
- User accounts, roles, OAuth (out of scope for v1).

## 4. Design

> Initial sketch. Detailed design: [architecture](../../specs/001-multi-tenant-foundation/architecture.md) · [data model](../../specs/001-multi-tenant-foundation/data-model.md) · [API contract](../../specs/001-multi-tenant-foundation/contracts/api.md)

**Data model**
```
tenants(id, slug UNIQUE, name, status[active|inactive], created_at, updated_at)
facilities(id, tenant_id FK, code, name, timezone, created_at)      UNIQUE(tenant_id, code)
teams(id, tenant_id FK, name, notification_emails TEXT[], created_at) UNIQUE(tenant_id, name)
api_keys(id, kind[admin|tenant_read|source], tenant_id NULL for admin,
         source_id NULL (used in 02), prefix, key_hash, created_at, revoked_at)
```

**API key format:** `snt_<prefix>_<secret>`. The `prefix` (8 chars) is stored in plain text for lookup; the full key is stored only as a hash. Key is shown once at creation.

**Endpoints (initial)**
```
POST   /v1/admin/tenants
GET    /v1/admin/tenants
GET    /v1/admin/tenants/{id}
PATCH  /v1/admin/tenants/{id}
POST   /v1/admin/tenants/{id}/facilities
POST   /v1/admin/tenants/{id}/teams
POST   /v1/admin/tenants/{id}/read-keys
GET    /v1/tenant/me                      # tenant-read key → shows own tenant
```

## 5. Key decisions
**Decided**
| Decision | Why | Rejected alternative |
|---|---|---|
| Shared tables + `tenant_id` | Matches PDF scope; simplest to operate. | DB/schema per tenant — heavy for v1. |
| Tenant comes from the API key, never from request body/path for tenant-scoped APIs | Removes a whole class of "pass another tenant's ID" bugs. | Trusting a `tenant_id` parameter. |
| Hash API keys (HMAC-SHA256 with a server-side pepper) | Keys are high-entropy random strings, so a fast hash is safe; a DB leak doesn't leak keys. | Storing plaintext; bcrypt (slow, unnecessary for random keys). |
| UUID primary keys | Safe to expose, no enumeration. | Auto-increment ints. |

| No Postgres Row-Level Security in v1 | Repository filter + isolation tests are simpler to learn and debug. | RLS now — extra moving parts; noted as a later hardening step. |
| Tenants are deactivated, never deleted | Keeps history for later incidents and alerts. | Hard delete — needs cascades and loses history. |
| First admin key comes from a CLI command | Prints the key once, stores only the hash. | Key in an env var (plaintext secret); auto-create on startup (secret in logs). |
| Keys of an inactive tenant return `401` and work again on reactivation | One switch turns a tenant's access off and on. | Revoking them all — every client needs new keys. |
| Keys are revoked through an admin endpoint | Revocation testable over HTTP; reused for source keys in 02. | CLI only. |
| No delete for facilities and teams in v1 | Later modules reference them. | Soft or hard delete. |

Full table with details: [architecture §6](../../specs/001-multi-tenant-foundation/architecture.md#6-decisions).

## 6. Deliverables
- Alembic migrations for the tables above.
- Admin and tenant routers, `TenantContext` dependency, tenant-filtered repository helper.
- Testcontainers-based integration tests.

## 7. Acceptance criteria
- [ ] Team email addresses are validated (invalid address → `422`).
- [ ] Admin can create "Hospital Group A" (2 facilities) and "Hospital Group B" (1 facility) and their teams via API.
- [ ] Admin endpoints return `401` without a key and `403` with a tenant-read key.
- [ ] A tenant-read key for A calling `/v1/tenant/me` returns A; there is no way to request B's data with it.
- [ ] Revoked keys return `401`.
- [ ] Database stores only key hashes; the plain key appears only in the create response.
- [ ] `alembic upgrade head` and `alembic downgrade base` both work on an empty DB.
- [ ] Isolation tests exist and pass.

## 8. Break-it exercises
- Write a query *without* the tenant filter helper — does any test catch it? If not, improve the tests.
- Create two facilities with the same code in one tenant — what stops it?
- Run a migration that adds a NOT NULL column to a table with data — what goes wrong and how do you fix it?

## 9. Contract for later modules
- `TenantContext` + tenant-filtered repository is **the** way to access tenant data.
- `api_keys` table and key format are reused for source keys in Module 02.
- `teams` are the notification targets in Module 11.
