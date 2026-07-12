# BrandFlow AI — Database Design

**Milestone:** M0 · PostgreSQL (Supabase) · SQLAlchemy 2.0 models · Alembic migrations
**Companions:** `architecture.md` (layering, tenancy decision), `requirements.md` (FR IDs referenced below)

---

## 1. Design principles

1. **Brand is the tenancy unit** (ADR-1). Every domain row is reachable from a `brand_id`, and every query filters by it via verified membership (SEC-5).
2. **Approval events are the spine.** `approval_events` is immutable and append-only; approval history (FR-APPR-5) and all analytics (FR-ANLT-1/2) are reads over this stream — no separately maintained aggregates to drift.
3. **Statuses/roles as `VARCHAR` + CHECK constraint**, not native PG enums: adding a value (e.g., a client-approval state if assumption A8 validates) is a trivial CHECK swap instead of an `ALTER TYPE` dance. Legal *transitions* live in application code (the state machine), not the database.
4. **Structured brand lists as JSONB** (`forbidden_words`, `preferred_ctas`, `competitors`, `products`, `services`): they are read as whole lists by the AI review and profile UI, never queried element-wise — relational child tables would be ceremony without benefit (FR-BRAND-3).
5. **AI scores as columns, not JSONB**: dashboard/analytics average them in SQL (FR-DASH-2), so they must be aggregatable and CHECK-constrained.
6. **Soft delete only where the PRD needs recovery/audit semantics** (content); users are deactivated (`is_active`), never deleted, to preserve event attribution.

## 2. ER diagram

```mermaid
erDiagram
    users ||--o{ brand_members : "belongs via"
    users ||--o{ refresh_tokens : has
    users ||--o{ password_reset_tokens : has
    brands ||--o{ brand_members : has
    brands ||--o{ brand_invitations : has
    brands ||--o{ content_items : contains
    brands ||--o{ activity_logs : records
    content_items ||--o{ content_assignees : "assigned to"
    users ||--o{ content_assignees : "works on"
    content_items ||--o{ content_versions : snapshots
    content_items ||--o{ media_attachments : attaches
    content_items ||--o{ approval_events : transitions
    content_items ||--o{ comments : discussed_in
    content_versions ||--o| ai_reviews : scored_by

    users {
        uuid id PK
        varchar email UK
        varchar password_hash
        varchar name
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    brands {
        uuid id PK
        varchar name
        varchar industry
        text target_audience
        text tone_of_voice
        text mission "nullable — extended profile (A5)"
        text vision "nullable"
        text personality "nullable"
        text guidelines "nullable"
        text positioning "nullable"
        text usp "nullable"
        jsonb competitors
        jsonb products
        jsonb services
        jsonb forbidden_words
        jsonb preferred_ctas
        uuid created_by FK
        timestamptz created_at
        timestamptz updated_at
    }
    brand_members {
        uuid brand_id PK,FK
        uuid user_id PK,FK
        varchar role "admin|manager|creator"
        timestamptz created_at
    }
    content_items {
        uuid id PK
        uuid brand_id FK
        varchar title
        text body
        varchar content_type "evergreen|campaign|trend"
        varchar status "draft|in_review|revision_requested|approved|scheduled|published|rejected"
        varchar channel "nullable"
        timestamptz expiry_at "required iff trend"
        timestamptz scheduled_for "nullable"
        timestamptz published_at "nullable"
        uuid created_by FK
        timestamptz deleted_at "soft delete"
        timestamptz created_at
        timestamptz updated_at
    }
    content_versions {
        uuid id PK
        uuid content_id FK
        int version_number
        varchar title
        text body
        jsonb attachments_manifest
        uuid created_by FK
        timestamptz created_at
    }
    approval_events {
        bigint id PK
        uuid content_id FK
        uuid brand_id FK "denormalized for analytics"
        uuid actor_id FK
        varchar from_status
        varchar to_status
        text note "nullable; required by app for revision/reject"
        timestamptz created_at
    }
    comments {
        uuid id PK
        uuid content_id FK
        uuid author_id FK
        text body
        timestamptz deleted_at "nullable"
        timestamptz created_at
    }
    ai_reviews {
        uuid id PK
        uuid content_version_id FK,UK
        varchar status "pending|complete|failed"
        smallint brand_consistency "0-100, nullable until complete"
        smallint originality
        smallint tone_match
        smallint readability
        smallint cta_quality
        smallint audience_match
        jsonb findings "deterministic + LLM findings"
        jsonb suggestions
        varchar model "nullable"
        text error "nullable"
        timestamptz created_at
        timestamptz completed_at
    }
    media_attachments {
        uuid id PK
        uuid content_id FK
        varchar storage_path
        varchar file_name
        varchar mime_type
        int size_bytes
        uuid uploaded_by FK
        timestamptz created_at
    }
    activity_logs {
        bigint id PK
        uuid brand_id FK
        uuid actor_id FK "nullable (system)"
        varchar action
        varchar entity_type
        uuid entity_id
        jsonb metadata
        timestamptz created_at
    }
```

Supporting tables not shown above: `refresh_tokens`, `password_reset_tokens`, `brand_invitations`, `content_assignees` — defined in §3.

## 3. Table definitions

Conventions: `id UUID PK DEFAULT gen_random_uuid()` unless noted; `created_at timestamptz NOT NULL DEFAULT now()`; `updated_at` maintained by the ORM; all FKs indexed.

### 3.1 Identity & auth (created in M2 migration)

**users** — FR-AUTH-1
`email VARCHAR(255) NOT NULL UNIQUE` (stored lowercased), `password_hash VARCHAR(255) NOT NULL`, `name VARCHAR(100) NOT NULL`, `is_active BOOLEAN NOT NULL DEFAULT true`.

**refresh_tokens** — SEC-2 (rotation with theft detection)
`user_id FK → users ON DELETE CASCADE`, `token_hash VARCHAR(255) NOT NULL UNIQUE`, `family_id UUID NOT NULL` (rotation lineage; reuse of a rotated member revokes the family), `expires_at timestamptz NOT NULL`, `revoked_at timestamptz NULL`. Index: `(user_id)`, `(family_id)`.

**password_reset_tokens** — FR-AUTH-5
`user_id FK CASCADE`, `token_hash VARCHAR(255) NOT NULL UNIQUE`, `expires_at timestamptz NOT NULL` (30 min), `used_at timestamptz NULL` (single-use).

### 3.2 Brand & membership (M3 migration) — FR-BRAND-*

**brands**
Required core (FR-BRAND-1): `name VARCHAR(120) NOT NULL`, `industry VARCHAR(120) NOT NULL`, `target_audience TEXT NOT NULL`, `tone_of_voice TEXT NOT NULL`. Extended optional profile (FR-BRAND-2, basis A5): `mission, vision, personality, guidelines, positioning, usp` all `TEXT NULL`; `competitors, products, services, forbidden_words, preferred_ctas` all `JSONB NOT NULL DEFAULT '[]'` (arrays of strings; app enforces case-insensitive uniqueness per FR-BRAND-3). `created_by FK → users ON DELETE RESTRICT`.

**brand_members** — FR-AUTH-4
Composite PK `(brand_id, user_id)`; `brand_id FK → brands ON DELETE CASCADE`, `user_id FK → users ON DELETE CASCADE`; `role VARCHAR(20) NOT NULL CHECK (role IN ('admin','manager','creator'))`. Index `(user_id)` for the brand-switcher query. "Last admin cannot leave/demote" is a service-layer rule (FR-BRAND-4 / AC-BRAND-3), not a constraint.

**brand_invitations** — FR-BRAND-4
`brand_id FK CASCADE`, `email VARCHAR(255) NOT NULL` (lowercased), `role` CHECK as above, `invited_by FK → users`, `status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','accepted','revoked'))`. Partial unique index `UNIQUE (brand_id, email) WHERE status = 'pending'`. Invitations attach on signup/login by email match.

### 3.3 Content (M3) — FR-CONT-*, FR-TREND-1

**content_items**
`brand_id FK → brands ON DELETE CASCADE`, `title VARCHAR(200) NOT NULL`, `body TEXT NOT NULL DEFAULT ''`,
`content_type VARCHAR(20) NOT NULL CHECK (content_type IN ('evergreen','campaign','trend'))`,
`status VARCHAR(30) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','in_review','revision_requested','approved','scheduled','published','rejected'))`,
`channel VARCHAR(50) NULL`, `expiry_at timestamptz NULL`, `scheduled_for timestamptz NULL`, `published_at timestamptz NULL`, `created_by FK → users RESTRICT`, `deleted_at timestamptz NULL`.
Table constraint (FR-TREND-1): `CHECK (content_type <> 'trend' OR expiry_at IS NOT NULL)`.
Indexes: `(brand_id, status) WHERE deleted_at IS NULL` (queues/dashboard), `(brand_id, expiry_at) WHERE deleted_at IS NULL` (countdown/escalation scans), `(brand_id, updated_at DESC)` (default lists).
Priority score is **not stored** — computed at read time from `content_type` + `expiry_at` (ADR-6, FR-TREND-3).

**content_assignees** — FR-CONT-6
Composite PK `(content_id, user_id)`; both FKs CASCADE; `assigned_by FK → users`. Index `(user_id)` for "My work".

**content_versions** — FR-APPR-7
`content_id FK CASCADE`, `version_number INT NOT NULL`, `title VARCHAR(200) NOT NULL`, `body TEXT NOT NULL`, `attachments_manifest JSONB NOT NULL DEFAULT '[]'`, `created_by FK`. `UNIQUE (content_id, version_number)`. Written in the same transaction as the submit-for-review transition. Immutable.

**media_attachments** — FR-CONT-5, SEC-8
`content_id FK CASCADE`, `storage_path VARCHAR(500) NOT NULL` (Supabase Storage key; access via signed URLs), `file_name VARCHAR(255) NOT NULL`, `mime_type VARCHAR(100) NOT NULL`, `size_bytes INT NOT NULL CHECK (size_bytes <= 10485760)`, `uploaded_by FK`.

### 3.4 Workflow spine (M3, written from M6) — FR-APPR-5, FR-ANLT-*

**approval_events** — immutable, append-only
`id BIGSERIAL PK` (insertion-ordered), `content_id FK CASCADE`, `brand_id FK NOT NULL` (denormalized so analytics never joins through soft-deleted content), `actor_id FK → users`, `from_status VARCHAR(30) NOT NULL`, `to_status VARCHAR(30) NOT NULL`, `note TEXT NULL` (service layer requires it for `revision_requested` and `rejected` per FR-APPR-4). Indexes: `(content_id, id)` (history timeline), `(brand_id, created_at)` (analytics windows).
No UPDATE/DELETE path exists in the application; enforced by convention + repository API surface.

**comments** — FR-APPR-6
`content_id FK CASCADE`, `author_id FK`, `body TEXT NOT NULL`, `deleted_at timestamptz NULL`. Index `(content_id, created_at)`. Flat thread (no parent_id) per MVP scope.

**ai_reviews** — FR-AI-1…4 (one per version; retry updates the row)
`content_version_id FK → content_versions CASCADE, UNIQUE`, `status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','complete','failed'))`, six score columns `SMALLINT NULL CHECK (x BETWEEN 0 AND 100)`: `brand_consistency, originality, tone_match, readability, cta_quality, audience_match`; `findings JSONB NOT NULL DEFAULT '[]'` (e.g., `{type:"forbidden_word", value:"cheap", source:"deterministic"}`), `suggestions JSONB NOT NULL DEFAULT '[]'`, `model VARCHAR(100) NULL`, `error TEXT NULL`, `completed_at timestamptz NULL`. Scores nullable until `complete`; deterministic findings persist even on `failed` (FR-AI-2/3).

### 3.5 Audit (M3, written from M4 on) — FR-LOG-*

**activity_logs** — immutable, append-only
`id BIGSERIAL PK`, `brand_id FK CASCADE`, `actor_id FK → users NULL` (system events), `action VARCHAR(60) NOT NULL` (dot-namespaced: `content.created`, `content.transitioned`, `comment.added`, `member.role_changed`, `ai_review.completed`, …), `entity_type VARCHAR(30) NOT NULL`, `entity_id UUID NOT NULL`, `metadata JSONB NOT NULL DEFAULT '{}'` (e.g., from/to status). Indexes: `(brand_id, created_at DESC)` (log view), `(brand_id, actor_id)` (filter by user).

## 4. Analytics query strategy (FR-ANLT-1/2 — no extra tables)

| Metric | Computation over `approval_events` |
|---|---|
| Average approval time | For each content item: first `to_status='in_review'` → first `to_status='approved'`; average the deltas in period |
| Approval bottlenecks | Per actor: mean(time between an item entering `in_review` and that actor's decision event); plus current longest-waiting `in_review` items |
| Revision count | Count of `to_status='revision_requested'` per content item; avg + distribution |
| Publishing speed | `content_items.created_at` → `published_at` for items published in period |
| Trend success (A15) | Among trend items with `expiry_at` in period: share with `published_at <= expiry_at` — labeled "on-time publish rate" |

Seed volumes (hundreds of items) need no materialization; `(brand_id, created_at)` index suffices. If p95 targets (NFR-8) are missed at M10, the escape hatch is a materialized view — a read-side change only, no schema migration.

## 5. Migration & seeding strategy

- **Alembic** with a fixed naming convention (`ix_`, `uq_`, `fk_`, `ck_` prefixes) set in SQLAlchemy metadata so autogenerate diffs are stable.
- **M2 migration:** `users`, `refresh_tokens`, `password_reset_tokens`.
- **M3 migration(s):** everything else, in FK order. Autogenerate is always hand-reviewed; CHECK constraints written explicitly.
- **Deploy:** Render release phase runs `alembic upgrade head` before app start (see `architecture.md` §7); every migration must downgrade cleanly (tested in CI on a scratch DB).
- **Seed script (M3):** one demo brand with full profile (incl. forbidden words + preferred CTAs so the AI review demos well), three users (admin/manager/creator), ~15 content items across all types and statuses with realistic approval-event histories — enough for dashboard, analytics, and the trial demo to look alive.

## 6. Known extension points (from `assumption_validation.md`)

| If validated… | Schema impact |
|---|---|
| A8 — client approval step | New status value in CHECK (`client_review`), optional `external_reviewers` table; state machine rows in code. No rework of the event spine |
| A3/A14 — email notifications | New `notifications` table behind the existing NotificationPort; zero changes to current tables |
| A13 — version diff UI | None — versions already store full snapshots |
| A10 fails — drop priority score | None — score was never stored |
