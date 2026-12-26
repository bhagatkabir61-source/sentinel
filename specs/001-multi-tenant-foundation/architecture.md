# Module 01 — Multi-Tenant Architecture

> Status: **Decided**. Covers FR-01, FR-02, FR-03, FR-07, NFR-07, NFR-08.
> Why and scope → [module brief](../../docs/modules/01-multi-tenant-foundation.md) · Tables → [data-model.md](./data-model.md) · Endpoints → [contracts/api.md](./contracts/api.md)

## 1. The idea

Many hospital groups share one Sentinel: one API, one database, one set of tables. Every tenant-owned row carries a `tenant_id`, and every query on those rows filters by it.

**The main rule:** a tenant caller never tells us which tenant it is. We work it out from its API key.

## 2. Components

```mermaid
flowchart LR
    Admin[Platform admin] -->|admin key| Auth
    Tenant[Tenant client] -->|tenant-read key| Auth
    subgraph API[services/api]
        Auth[Authenticate key] --> AR[Admin router]
        Auth --> TC[TenantContext]
        TC --> TR[Tenant router]
    end
    subgraph LIB[libs/sentinel_common]
        Repo[Tenant-scoped repository]
    end
    AR --> Repo
    TR --> Repo
    Repo --> DB[(Postgres)]
```

| Component | Location | Responsibility |
|---|---|---|
| Key authentication | `services/api` · `tenants/api_keys.py` | Parse, look up and verify a key |
| `TenantContext` | `services/api` · `tenants/context.py` | Hold the verified `tenant_id` for one request |
| Routers and service | `services/api` · `tenants/` | HTTP handling and business rules |
| Models and scoped repository | `libs/sentinel_common` · `db/` | Tables, and queries that always filter by tenant |

Modules 02, 04, 06, 07 and 08 import key authentication and `TenantContext` from `tenants/` for their own endpoints.

Models and the repository are shared because later workers (07–11) read and write the same database.

## 3. Request flows

### Tenant request

```mermaid
sequenceDiagram
    participant C as Tenant client
    participant A as Auth
    participant R as Router
    participant S as Scoped repository
    participant D as Postgres
    C->>A: GET /v1/tenant/me + X-API-Key
    A->>D: Find key by prefix
    D-->>A: Hash, kind, tenant_id, revoked_at
    A->>A: Verify hash, revocation, kind, tenant status
    A->>R: TenantContext(tenant_id)
    R->>S: Read using context
    S->>D: SELECT ... WHERE tenant_id = context.tenant_id
    D-->>C: Own data only
```

### Admin request

An admin key belongs to no tenant, so the tenant comes from the URL (`/v1/admin/tenants/{id}/...`). This is safe because only admin keys reach these routes. After checking that the tenant exists, the admin code uses the **same scoped repository**, bound to that ID.

## 4. API keys

An API key works like a password for a program. It tells us who is calling, and we never store the key itself.

### Example: Apollo gets a key

The admin creates a read key for Apollo. Sentinel generates this (secret shortened here):

```text
snt_a1b2c3d4_9f8e7d6c...
 |     |         |
 |     |         secret: the private part, 32 random bytes as hex
 |     prefix: a public label used to find the key, 8 hex characters
 "this is a Sentinel key"
```

Apollo sees the full key **once**. The database keeps only this:

| prefix | key_hash | tenant | revoked_at |
|---|---|---|---|
| `a1b2c3d4` | `3abc503c...` | Apollo | empty |

A **hash** is a one-way fingerprint: the same key always gives the same hash, but the hash cannot be turned back into the key. If the database leaks, the attacker has no usable keys.

### What happens on each request

1. Apollo sends the full key in `X-API-Key`.
2. We find the row with prefix `a1b2c3d4`.
3. We hash the key we received and compare it with the stored hash.
4. They match, the key is not revoked and Apollo is active, so the caller is Apollo.

To **revoke** a key, we fill in `revoked_at`. The row stays as history, but the key stops working.

### What the caller gets back

| Situation | Response | Meaning |
|---|---|---|
| Key is missing, wrong or revoked, or its tenant is inactive | `401` | "I don't accept this key" |
| Apollo's read key is used on an admin route | `403` | "I know you, but you can't do this" |
| Apollo asks for a record that belongs to Fortis | `404` | "Not found", so Apollo never learns that it exists |

### Implementation rules

- Hash with `HMAC-SHA256(pepper, full_key)`. The **pepper** is an extra secret in `SENTINEL_API_KEY_PEPPER`, kept outside the database. Changing it invalidates every existing key.
- Compare hashes with `hmac.compare_digest`, so response time reveals nothing about the hash.
- Never log a full key; log its prefix.

## 5. How isolation is enforced

| Layer | Protection | Stops |
|---|---|---|
| Authentication | Tenant comes from the key | A caller claiming to be another tenant |
| Repository | Cannot be created without a `tenant_id`; adds the filter to every query | A developer forgetting the `WHERE` |
| Database | Composite foreign keys containing `tenant_id` | Rows of one tenant linking to another's |
| Tests | Tenant B's key tries to reach tenant A's data on every tenant endpoint | Regressions |

Intended shape of the repository (illustrative):

```python
class TenantRepository[T]:
    def __init__(self, session: AsyncSession, tenant_id: UUID, model: type[T]): ...

    async def get(self, id: UUID) -> T | None:
        stmt = select(self.model).where(
            self.model.tenant_id == self.tenant_id,
            self.model.id == id,
        )
        return await self.session.scalar(stmt)
```

**Known limit:** code that bypasses the repository and queries the session directly is not filtered. Review and isolation tests cover this in v1. Postgres Row-Level Security would close the gap in the database itself.

## 6. Decisions

Confirmed on 2026-12-26 at pre-dev.

| # | Question | Decision | Reason |
|---|---|---|---|
| 1 | Use Row-Level Security in v1? | No: repository filter + isolation tests | Simpler to learn and debug; RLS is noted as later hardening (see the known limit in §5) |
| 2 | Delete or deactivate tenants? | Deactivate only (`PATCH` status); no `DELETE` route | Keeps history; later incidents and alerts point at the tenant |
| 3 | How is the **first** admin key created? | A CLI command that prints the key once and stores only its hash; it can be run again for more admin keys | Every admin endpoint already needs an admin key; no secret in config or logs |
| 4 | What happens to keys of an inactive tenant? | Rejected with `401`, checked at request time; they work again on reactivation | One switch turns off all of a tenant's access |
| 5 | How are keys revoked? | `POST /v1/admin/api-keys/{key_id}/revoke` sets `revoked_at` (`204`) | The brief requires revoked keys to fail but lists no way to revoke |
| 6 | Can facilities and teams be deleted? | Not in v1; create, list and update only | Later modules (08, 11) reference them |
