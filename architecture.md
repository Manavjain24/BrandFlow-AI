# BrandFlow AI — Architecture

**Milestone:** M0 · Stack is fixed by the PRD: Next.js App Router + TypeScript + Tailwind + shadcn/ui + TanStack Query + RHF + Zod · FastAPI + SQLAlchemy + Alembic + PostgreSQL + JWT · Vercel + Render + Supabase.

---

## 1. System context

```mermaid
flowchart LR
    U[Browser<br/>Marketing team] -->|HTTPS| FE[Next.js app<br/>Vercel]
    FE -->|REST /api/v1, JWT| BE[FastAPI<br/>Render]
    BE --> DB[(PostgreSQL<br/>Supabase)]
    FE -->|signed upload/read URLs| ST[(Supabase Storage<br/>media)]
    BE -->|score + suggest| AI[LLM provider<br/>Claude API]
    BE -.->|issues signed URLs| ST
```

- **Next.js** owns all UI, client-side auth state, and route protection; it talks only to the FastAPI backend (and to Supabase Storage with short-lived signed URLs issued by the backend).
- **FastAPI** owns all business rules: RBAC, the approval state machine, priority computation, AI orchestration, activity logging. The frontend is never trusted with authorization decisions.
- **Supabase** is used as managed Postgres + file storage only. We deliberately do **not** use Supabase Auth or client-side row-level access from the browser — auth is PRD-mandated JWT via FastAPI, and one authorization brain (the API) is safer than two half-brains.

## 2. Repository layout (monorepo)

```
brandflow/
├── web/                          # Next.js App Router (Vercel)
│   ├── app/                      # routes only — thin, compose features
│   │   ├── (public)/             # landing, login, signup, forgot-password (SEO, indexable)
│   │   └── (app)/                # authenticated shell: dashboard, content, brand, analytics, activity
│   ├── features/                 # feature-based architecture (NFR-2)
│   │   ├── auth/      ├── brand/     ├── content/
│   │   ├── approval/  ├── trend/     ├── ai-review/
│   │   ├── dashboard/ ├── analytics/ └── activity/
│   │   │   # each: components/ hooks/ api.ts schemas.ts types.ts
│   ├── components/ui/            # shadcn/ui primitives + shared composites (DataTable, EmptyState, StatusBadge…)
│   ├── lib/                      # api-client (fetch wrapper w/ auth+refresh), query-client, utils
│   └── ...config (strict tsconfig, eslint, tailwind)
├── api/                          # FastAPI (Render)
│   ├── app/
│   │   ├── api/v1/               # routers: auth, brands, members, content, approvals, comments,
│   │   │                         #          versions, ai_reviews, dashboard, analytics, activity
│   │   ├── core/                 # settings (pydantic-settings), security (JWT, hashing), rate limit, deps
│   │   ├── models/               # SQLAlchemy 2.0 mapped classes
│   │   ├── schemas/              # Pydantic v2 request/response models
│   │   ├── services/             # business logic (see §4) — routers stay thin
│   │   ├── repositories/         # query layer per aggregate
│   │   └── main.py
│   ├── alembic/                  # migrations
│   └── tests/                    # unit + API tests
└── docs/                         # M0 docs live at repo root per PRD; as-built docs added M13
```

**Rule:** features may import from `components/ui` and `lib`, never from each other's internals; cross-feature needs go through each feature's public `index.ts`. Enforced by ESLint import rules.

## 3. Frontend architecture

- **Routing/auth:** middleware guards `(app)` routes by presence of the refresh cookie (fast redirect), while real authorization happens on the API. Access token lives in memory (never localStorage); a fetch wrapper in `lib/api-client.ts` attaches it and transparently refreshes on 401 (single-flight so parallel queries don't stampede the refresh endpoint).
- **Server state:** TanStack Query exclusively — query keys namespaced per brand (`[brandId, 'content', filters]`) so brand switching is cache-correct. Mutations: optimistic for comments/assignment (NFR-6) with rollback; state transitions are *pessimistic* (server-confirmed with pending UI) because an optimistic "Approved" that fails is a lie about the core domain.
- **Forms:** React Hook Form + Zod resolvers; Zod schemas per feature in `schemas.ts` mirror Pydantic models — the API is authoritative (SEC-4).
- **UI system:** shadcn/ui primitives; shared composites (`EmptyState`, `ErrorState`, skeletons, `StatusBadge`, `CountdownBadge`, `ScoreGauge`) guarantee NFR-5 consistency. Status colors carry text labels too (a11y — never color alone).
- **Accessibility:** semantic landmarks, focus management on route/dialog changes, `aria-live` for transition results and countdown escalations, full keyboard path through the approve flow (tested in M11).

## 4. Backend architecture

Layered, dependency-injected:

```
Router (HTTP, validation) → Service (business rules) → Repository (queries) → PostgreSQL
                              │
                              ├── ApprovalStateMachine (pure module)
                              ├── PriorityScorer (pure function)
                              ├── AIReviewService → AIProvider interface (Claude | Mock)
                              ├── ActivityLogger (called by services, same tx)
                              └── NotificationPort (in-app now; email adapter later — A3/A14 hatch)
```

Key mechanics:

- **RBAC dependency:** `require_brand_role(min_role)` FastAPI dependency resolves (user, brand, membership) per request; routers declare the minimum role. Brand ID always comes from the path and is checked against membership — never from the body (SEC-5).
- **Approval state machine** is one pure module holding the legal-transition table `{(from, to): required_role, requires_note, requires(...)}` used by both the transition endpoint and tests. Adding a state (e.g., client approval if A8 validates) = one row + migration-free enum extension (statuses stored as `VARCHAR` with CHECK constraint, see database doc).
- **Approval events are the spine:** every transition writes an immutable `approval_events` row and an `activity_logs` row **in the same transaction** as the status update — analytics (M10) and history (FR-APPR-5) are pure reads over this stream; no separate capture path to drift.
- **AI review flow (advisory by construction):** submit-for-review commits the transition first, then triggers scoring via FastAPI `BackgroundTasks` (sufficient for MVP scale; a queue would be premature). Deterministic checks (forbidden words, CTA presence) run in-process and are stored even when the LLM call fails; LLM scores/suggestions are validated against a strict Pydantic schema before storage. Review status: `pending → complete | failed(retryable)`. Nothing in the approval path ever reads AI results as a precondition (FR-AI-3).
- **Priority score** = pure function `score(type, expiry, now)`; computed at read time in queries (indexed on `expiry_at`), not stored — no staleness, trivially replaced by deadline sort if A10 fails.
- **Errors:** one exception hierarchy → consistent envelope `{error: {code, message, details}}`; 409 for illegal transitions, 403 vs 404 policy: non-members get 404 (existence hiding), members lacking role get 403.
- **Rate limiting:** slowapi on auth endpoints and the AI trigger (SEC-3).

## 5. API design conventions

- `/api/v1` prefix; resources: `/auth/*`, `/brands`, `/brands/{id}/members|content|activity|dashboard|analytics`, `/content/{id}/transitions|comments|versions|ai-reviews|attachments`.
- Transitions are **one endpoint**: `POST /content/{id}/transitions {to_status, note?}` — the state machine, not the router surface, is the source of truth.
- Pagination on lists: `?limit&offset` with a `total` count (amended in M5 — offset is correct and simpler at MVP volumes; cursor pagination is the designated upgrade if list sizes ever make OFFSET scans measurable). Filters as query params validated by Pydantic.
- OpenAPI auto-docs exposed in non-prod; exported as part of M13 API documentation.

## 6. Security architecture (SEC-1…8)

| Concern | Design |
|---|---|
| Passwords | bcrypt via passlib; strength rules mirrored client (Zod) and server (Pydantic) |
| Tokens | Access JWT ≤15 min (HS256, env secret), in memory only. Refresh: 14-day rotating opaque token, stored **hashed**, httpOnly + Secure + SameSite=strict cookie scoped to the refresh path; reuse of a rotated token revokes the whole family |
| Tenancy | Every brand-scoped query filters by brand_id from verified membership; API tests assert cross-tenant 404s |
| Input | Pydantic v2 everywhere; SQLAlchemy ORM only (SEC-6); media MIME/size validated server-side (SEC-8) |
| Transport/headers | HTTPS everywhere; CORS locked to the Vercel origin; standard security headers on both apps |
| Secrets | pydantic-settings from env; `.env.example` documents every variable (SEC-7); AI key only on the API |

## 7. Deployment topology

| Tier | Platform | Notes |
|---|---|---|
| `web/` | Vercel | Preview deploys per PR; env: API base URL |
| `api/` | Render | uvicorn; Alembic `upgrade head` release step before start; health endpoint for warm-up (free-tier cold-start mitigation) |
| DB + media | Supabase | Postgres (API connects via pooled connection string); Storage bucket for media, private, accessed by short-lived signed URLs issued by the API |

Environments: local (docker-compose Postgres or Supabase local), production. CI (GitHub Actions): lint + typecheck + tests on both packages; deploy on main.

## 8. Key decisions (ADR summary)

| # | Decision | Alternatives considered | Why |
|---|---|---|---|
| 1 | Brand = tenancy unit; per-brand roles | Org → brands hierarchy | PRD's top-level action is "Create Brand"; agencies get multi-brand via multiple memberships; org layer is additive later if needed — YAGNI now |
| 2 | Custom JWT auth on FastAPI, not Supabase Auth | Supabase Auth + RLS | PRD mandates JWT/FastAPI auth explicitly; single authorization brain; trial rubric wants auth built, not bought |
| 3 | Access token in memory + rotating refresh cookie | localStorage JWT | XSS cannot exfiltrate a usable long-lived credential; rotation detects theft |
| 4 | Transitions via one endpoint + pure state machine | Per-action endpoints (approve/reject/…) | One enforcement point, exhaustively unit-testable, extensible for A8 |
| 5 | AI behind provider interface, advisory-only, background-task execution | Inline blocking call; hard queue (Celery/Redis) | Caps assumption A6's blast radius; mock provider enables tests; queue is premature at MVP scale |
| 6 | Priority computed at read time | Stored/cron-updated score | Time-dependent value can't go stale; formula swap is code-only (A10 hatch) |
| 7 | Activity log + approval events written in-transaction by services | Middleware/DB triggers | Explicit, testable, and events carry domain meaning (notes, from→to) that middleware can't infer |
| 8 | NotificationPort abstraction, in-app only for MVP | Build email/Slack now | A3/A14 unvalidated; port makes the email adapter a small, non-invasive add if validation demands it |
| 9 | Browser talks only to the Next.js origin; `/api/v1/*` is proxied to FastAPI via rewrites | Direct cross-origin calls to Render + `SameSite=None` cookie | With web on Vercel and API on Render (different sites), a cross-site refresh cookie is blocked by Safari ITP and defeats `SameSite=Strict`; the rewrite keeps the cookie first-party, works in every browser, and removes browser-facing CORS. A `brandflow_session` marker cookie (no secret content) enables middleware UX redirects while the httpOnly refresh cookie stays scoped to `/api/v1/auth` |
