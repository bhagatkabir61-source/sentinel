# Module 01 — API Contract

> Status: **Decided**. Auth and isolation rules → [architecture.md](../architecture.md)

Every request sends its key in the `X-API-Key` header, the same header Module 04 uses for ingestion.

## Admin endpoints (admin key)

| Method | Path | Purpose | Success |
|---|---|---|---|
| POST | `/v1/admin/tenants` | Create a tenant | `201` |
| GET | `/v1/admin/tenants` | List tenants | `200` |
| GET | `/v1/admin/tenants/{id}` | Get one tenant | `200` |
| PATCH | `/v1/admin/tenants/{id}` | Rename, deactivate or reactivate | `200` |
| POST | `/v1/admin/tenants/{id}/facilities` | Add a facility | `201` |
| GET | `/v1/admin/tenants/{id}/facilities` | List facilities | `200` |
| PATCH | `/v1/admin/tenants/{id}/facilities/{facility_id}` | Update a facility | `200` |
| POST | `/v1/admin/tenants/{id}/teams` | Add a team | `201` |
| GET | `/v1/admin/tenants/{id}/teams` | List teams | `200` |
| PATCH | `/v1/admin/tenants/{id}/teams/{team_id}` | Update a team | `200` |
| POST | `/v1/admin/tenants/{id}/read-keys` | Create a tenant-read key | `201` |
| POST | `/v1/admin/api-keys/{key_id}/revoke` | Revoke a key | `204` |

The facility and team `GET`/`PATCH` routes and the revoke route are additions to the brief's initial list.

## Tenant endpoints (tenant-read key)

These are the endpoints a hospital calls with its own key. Module 01 has one:

| Method | Path | Purpose | Success |
|---|---|---|---|
| GET | `/v1/tenant/me` | "Which hospital am I?" Returns the caller's own tenant | `200` |

**Example:** Apollo and Fortis call the same URL, and each gets only its own details.

| Who calls | Key sent | Response |
|---|---|---|
| Apollo | Apollo's key | Apollo's details |
| Fortis | Fortis's key | Fortis's details |

**Rule:** the caller never sends a `tenant_id`, whether in the URL or the body. Sentinel finds the tenant from the key, so Apollo has no way to ask for Fortis's data.

## Examples

The **request body** is what the caller sends. The **response** is what Sentinel sends back. Every request also needs the `X-API-Key` header.

### 1. Create a tenant

**Endpoint:** `POST /v1/admin/tenants`

**Key:** admin

**Request body:**

```json
{
  "slug": "hospital-group-a",
  "name": "Hospital Group A"
}
```

**Response:** `201 Created`

```json
{
  "id": "7d0f6c1e-3b0a-4c55-9a44-0c6f5f0e2b11",
  "slug": "hospital-group-a",
  "name": "Hospital Group A",
  "status": "active",
  "created_at": "2026-01-01T09:00:00Z",
  "updated_at": "2026-01-01T09:00:00Z"
}
```

The `id` in this response is the `{id}` used in the next three URLs.

### 2. Create a facility

**Endpoint:** `POST /v1/admin/tenants/{id}/facilities`

**Key:** admin

**Request body:**

```json
{
  "code": "facility-1",
  "name": "Facility 1",
  "timezone": "Asia/Kolkata"
}
```

**Response:** `201 Created`

```json
{
  "id": "c1e4a9d2-6b7f-4f0e-8a53-2d9b7c6e1f33",
  "tenant_id": "7d0f6c1e-3b0a-4c55-9a44-0c6f5f0e2b11",
  "code": "facility-1",
  "name": "Facility 1",
  "timezone": "Asia/Kolkata",
  "created_at": "2026-01-01T09:02:00Z",
  "updated_at": "2026-01-01T09:02:00Z"
}
```

### 3. Create a team

**Endpoint:** `POST /v1/admin/tenants/{id}/teams`

**Key:** admin

**Request body:**

```json
{
  "name": "LIS Support",
  "notification_emails": ["lis-support@example.com"]
}
```

**Response:** `201 Created`

```json
{
  "id": "2f6d1a52-7a0e-4a3c-9b61-5d3f8e7c1a90",
  "tenant_id": "7d0f6c1e-3b0a-4c55-9a44-0c6f5f0e2b11",
  "name": "LIS Support",
  "notification_emails": ["lis-support@example.com"],
  "created_at": "2026-01-01T09:03:00Z",
  "updated_at": "2026-01-01T09:03:00Z"
}
```

### 4. Create a tenant-read key

**Endpoint:** `POST /v1/admin/tenants/{id}/read-keys`

**Key:** admin

**Request body:** none

**Response:** `201 Created`

```json
{
  "id": "b5a5b7c0-58a1-4a0e-8d0b-6a3f0d9c7e22",
  "kind": "tenant_read",
  "prefix": "a1b2c3d4",
  "key": "snt_a1b2c3d4_<secret>",
  "created_at": "2026-01-01T09:05:00Z"
}
```

`key` is shown only in this response and never again.

### 5. Show my own tenant

**Endpoint:** `GET /v1/tenant/me`

**Key:** tenant-read (the one created in example 4)

**Request body:** none

**Response:** `200 OK`

```json
{
  "id": "7d0f6c1e-3b0a-4c55-9a44-0c6f5f0e2b11",
  "slug": "hospital-group-a",
  "name": "Hospital Group A",
  "status": "active",
  "created_at": "2026-01-01T09:00:00Z",
  "updated_at": "2026-01-01T09:00:00Z"
}
```

### 6. Revoke a key

**Endpoint:** `POST /v1/admin/api-keys/{key_id}/revoke`

**Key:** admin

**Request body:** none

**Response:** `204 No Content` (empty)

`{key_id}` is the `id` from the response in example 4.

## Errors

| Status | When |
|---|---|
| `401` | Key missing, malformed, unknown, revoked, or its tenant is inactive |
| `403` | Valid key of the wrong kind |
| `404` | Record does not exist or belongs to another tenant |
| `409` | Duplicate tenant slug, facility code or team name |
| `422` | Invalid input, such as a bad email address or timezone |
