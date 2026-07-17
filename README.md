# BrandFlow AI

Content approval workflows for marketing teams: centralized feedback, trend deadlines, and AI-assisted brand review. Built for the Digital Heroes Full Stack Developer Trial.

**Value proposition:** publish better content faster while protecting brand identity — not produce more content.

## Status

| Milestone | State |
|---|---|
| M0 — Requirements, planning, architecture, database design | ✅ Approved |
| M1 — Project setup | ✅ Approved |
| M2 — Authentication (signup, login, JWT + rotating refresh cookie, forgot password, rate limiting) | ✅ Approved |
| M3 — Database (full domain schema, migrations, demo seed) | ✅ Approved |
| M4 — Brand workspace (profile, members & roles, invitations, switcher) | ✅ Approved |
| M5 — Content CRUD (editor with autosave, media, assignment, filtered list) | ✅ Approved |
| M6 — Approval workflow (state machine, versions, history, comments) | ✅ Approved |
| M7 — Trend priority (formula, countdown, escalation, expiry) | ✅ Approved |
| M8 — AI brand review (advisory scores, deterministic checks, graceful degradation) | ✅ Approved |
| M9 — Dashboard (role-aware queue, KPIs, escalations, brand scores) | ✅ Approved |
| M10 — Analytics (approval time, bottlenecks, revisions, publishing speed, trend on-time) + activity log | ✅ Approved |
| M11 — Testing (unit + API + E2E critical journey, axe a11y, 90% coverage) | ✅ Approved |
| M12 — Deployment (Render/Vercel config, security headers, migrate-on-deploy, SEC audit) | ✅ Approved |
| M13 — Documentation (guides, API reference, OpenAPI export) | 🔍 In review |

## Documentation

**Developer & operator guides** ([`docs/`](docs)):

| Doc | Purpose |
|---|---|
| [docs/API.md](docs/API.md) | Endpoint reference, auth model, error envelope |
| [docs/openapi.json](docs/openapi.json) | Machine-readable OpenAPI spec |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Supabase → Render → Vercel, step by step |
| [docs/ENVIRONMENT.md](docs/ENVIRONMENT.md) | Every environment variable |
| [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) | Setup, project shape, checks, DB changes |
| [SECURITY.md](SECURITY.md) | SEC-1…8 audit and hardening |

**Product & design docs** (the M0 specification set):

| Doc | Purpose |
|---|---|
| [assumption_validation.md](assumption_validation.md) | Assumption audit, interview guide, feature evidence classification |
| [requirements.md](requirements.md) | Functional/non-functional requirements with PRD traceability |
| [acceptance_criteria.md](acceptance_criteria.md) | Given/When/Then criteria per requirement |
| [plan.md](plan.md) | Milestone plan M0–M13 with exit gates |
| [architecture.md](architecture.md) | System architecture and ADRs |
| [database_design.md](database_design.md) | ER diagram, tables, migration strategy |

## Repository layout

```
web/   Next.js 16 (App Router) · TypeScript strict · Tailwind v4 · shadcn/ui
       TanStack Query · React Hook Form · Zod        → deploys to Vercel
api/   FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL → deploys to Render
       (database: Supabase)
```

## Quick start

Prerequisites: Node.js ≥ 20 (LTS), Python ≥ 3.13.

### API (terminal 1)

```bash
cd api
python -m venv .venv
.venv\Scripts\activate          # Windows · macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
alembic upgrade head            # create the schema (SQLite dev.db by default)
python -m app.db.seed           # optional: load the demo brand + users
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs · Health: http://localhost:8000/health

**Demo accounts** (after seeding) — all share password `demo-pass-123`:

| Email | Role |
|---|---|
| `admin@brandflow.demo` | Admin |
| `manager@brandflow.demo` | Manager |
| `creator@brandflow.demo` | Creator |

The seed creates one fully-profiled brand ("Lumen Coffee Co.") with content across
every type and status and realistic approval histories. It is idempotent.

### Web (terminal 2)

```bash
cd web
npm install
copy .env.example .env.local    # macOS/Linux: cp .env.example .env.local
npm run dev
```

App: http://localhost:3000 — the landing page shows a live **API status** badge; if it reads "API ok", the full pipe (Next.js → FastAPI) works.

## Checks

| Where | Command | What |
|---|---|---|
| `web/` | `npm run lint` | ESLint (`no-explicit-any` is an error) |
| `web/` | `npm run typecheck` | `tsc --noEmit`, strict mode |
| `web/` | `npm run build` | Production build |
| `api/` | `ruff check .` | Lint |
| `api/` | `pytest` | Tests (162; add `--cov=app` for coverage) |
| `web/` | `npm run e2e` | Playwright critical journey + axe a11y (needs both servers up) |

CI runs all of the above on every push/PR ([.github/workflows/ci.yml](.github/workflows/ci.yml)), including a dedicated E2E job.

## Deployment

Full step-by-step guide: **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**. In short:

- **Database → Supabase:** create a project; use the *pooled* connection string.
- **API → Render:** [render.yaml](render.yaml) blueprint — set `DATABASE_URL`, `CORS_ORIGINS`, and `FRONTEND_URL` in the dashboard (`JWT_SECRET` is auto-generated). Migrations run on deploy via `alembic upgrade head`.
- **Web → Vercel:** import the repo, set *Root Directory* to `web`, add the server-side env var `API_URL` (the Render URL). The Next.js rewrite proxies API calls, so no API host is exposed to the browser (ADR-9).

## Environment variables

Full reference: **[docs/ENVIRONMENT.md](docs/ENVIRONMENT.md)**. Templates live in [`web/.env.example`](web/.env.example) and [`api/.env.example`](api/.env.example); secrets are only ever provided via environment (SEC-7).
