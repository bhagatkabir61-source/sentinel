# Module 01 — Data Model

> Status: **Decided**. Design and reasons → [architecture.md](./architecture.md)

```mermaid
erDiagram
    TENANTS ||--o{ FACILITIES : has
    TENANTS ||--o{ TEAMS : has
    TENANTS |o--o{ API_KEYS : owns
```

All IDs are UUIDs. All timestamps are `TIMESTAMPTZ` in UTC.

## tenants

| Column | Type | Rules |
|---|---|---|
| `id` | UUID | Primary key |
| `slug` | TEXT | Unique, e.g. `hospital-group-a` |
| `name` | TEXT | Required |
| `status` | TEXT | `active` (default) or `inactive` |
| `created_at`, `updated_at` | TIMESTAMPTZ | Required |

## facilities

| Column | Type | Rules |
|---|---|---|
| `id` | UUID | Primary key |
| `tenant_id` | UUID | Required, FK → `tenants.id` |
| `code` | TEXT | Required |
| `name` | TEXT | Required |
| `timezone` | TEXT | Required, IANA name such as `Asia/Kolkata` |
| `created_at`, `updated_at` | TIMESTAMPTZ | Required |

Unique: `(tenant_id, code)` and `(tenant_id, id)`.

## teams

| Column | Type | Rules |
|---|---|---|
| `id` | UUID | Primary key |
| `tenant_id` | UUID | Required, FK → `tenants.id` |
| `name` | TEXT | Required |
| `notification_emails` | TEXT[] | At least one; format validated by the API |
| `created_at`, `updated_at` | TIMESTAMPTZ | Required |

Unique: `(tenant_id, name)` and `(tenant_id, id)`.

## api_keys

| Column | Type | Rules |
|---|---|---|
| `id` | UUID | Primary key |
| `kind` | TEXT | `admin`, `tenant_read` or `source` |
| `tenant_id` | UUID | FK → `tenants.id`; empty only for admin keys |
| `source_id` | UUID | Used from Module 02, which also adds its foreign key |
| `prefix` | TEXT | Unique; used for lookup |
| `key_hash` | TEXT | Required; the full key is never stored |
| `created_at` | TIMESTAMPTZ | Required |
| `revoked_at` | TIMESTAMPTZ | Empty while the key is active |

A `CHECK` constraint keeps each kind consistent:

| Kind | `tenant_id` | `source_id` |
|---|---|---|
| `admin` | empty | empty |
| `tenant_read` | required | empty |
| `source` | required | required |

## Why `(tenant_id, id)` is also unique

`id` is already unique, so this looks redundant. Postgres needs it as the target of a **composite foreign key**. In Module 02, `sources` can then declare:

```sql
FOREIGN KEY (tenant_id, facility_id) REFERENCES facilities (tenant_id, id)
```

The database itself then refuses a source in tenant A that points to a facility in tenant B.

## Differences from the brief

- `updated_at` added to `facilities` and `teams`, because both can be edited.
- `(tenant_id, id)` unique constraints and the `api_keys` check added.

## Migration rules

- Foreign keys use `ON DELETE RESTRICT`; tenants are deactivated, not deleted.
- Both `alembic upgrade head` and `alembic downgrade base` must work on an empty database.
