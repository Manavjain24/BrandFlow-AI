# BrandFlow AI — Contribution Guide

## Getting set up

Follow the [Quick start](../README.md#quick-start) to run the API (`api/`) and
web (`web/`) locally. Prerequisites: Node.js ≥ 20, Python ≥ 3.13.

> **Dev-install note:** `api/requirements-dev.txt` currently pins `httpx2`,
> which is **not** the `httpx` that FastAPI's `TestClient` imports. If a fresh
> `pip install -r requirements-dev.txt` fails at test-collection with a missing
> `httpx`, install it explicitly (`pip install "httpx>=0.28"`) or change that
> line to `httpx>=0.28`. Production (`requirements.txt`) is unaffected. See
> [SECURITY.md](../SECURITY.md) → Known issues.

## Project shape

Feature-based architecture on both sides (NFR-2):

```
web/features/<feature>/   components/ hooks.ts api.ts schemas.ts index.ts
web/components/ui/         shared shadcn primitives + composites
web/lib/                   api-client, auth-token, query-client
api/app/api/v1/            routers (thin — HTTP + validation only)
api/app/services/          business logic (state machine, priority, AI, …)
api/app/models/            SQLAlchemy 2.0 models
api/app/schemas/           Pydantic request/response models
```

Rules of thumb:
- **Routers stay thin.** Business rules live in `services/`; routers wrap them.
- **Features don't import each other's internals** — go through the feature's
  `index.ts`. Enforced by ESLint import rules.
- **The API is authoritative.** Zod schemas mirror Pydantic, but the server
  always re-validates (SEC-4).
- **Brand id comes from the path**, never the request body, and every
  brand-scoped route resolves membership via `require_brand_role` (SEC-5).

## Before you push — the same checks CI runs

| Where | Command |
|---|---|
| `api/` | `ruff check .` |
| `api/` | `pytest` (add `--cov=app --cov-report=term-missing` for coverage) |
| `web/` | `npm run lint` (`no-explicit-any` is an error — NFR-1) |
| `web/` | `npm run typecheck` |
| `web/` | `npm run build` |
| `web/` | `npm run e2e` (Playwright critical journey + axe a11y; needs both servers running) |

CI ([.github/workflows/ci.yml](../.github/workflows/ci.yml)) runs web
lint/typecheck/build, api ruff/pytest-with-coverage, and the E2E job on every
push and PR.

## Database changes

1. Edit the SQLAlchemy models in `api/app/models/`.
2. Generate a migration: `alembic revision --autogenerate -m "what changed"`.
3. **Review it by hand** — confirm constraint names use the project convention
   (`ix_`/`uq_`/`fk_`/`ck_`) and CHECK constraints are explicit.
4. Verify it round-trips: `alembic upgrade head && alembic downgrade -1 &&
   alembic upgrade head`.

## Commit & PR conventions

- Reference requirement IDs (`FR-…`, `NFR-…`, `SEC-…`) in commit messages so
  every change traces back to the PRD.
- Keep changes scoped to one concern; anything not traceable to the PRD goes
  to a backlog note, not into the change.
- A change is "done" when its checks pass and, for user-visible behavior, it's
  been exercised end-to-end (not only unit-tested).

## Where to read next

- [architecture.md](../architecture.md) — system design and ADRs (incl. ADR-9
  rewrite proxy, ADR-4 state machine, ADR-5 AI provider interface).
- [database_design.md](../database_design.md) — ER diagram and table reference.
- [API.md](API.md) — endpoint reference; [`openapi.json`](openapi.json) — spec.
- [assumption_validation.md](../assumption_validation.md) — which features are
  validated vs. assumption-based, and why some are deliberately thin.
