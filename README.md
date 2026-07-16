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
| M12 — Deployment (Render/Vercel config, security headers, migrate-on-deploy, SEC audit) | 🔍 In review |
| M13 — Documentation | ⏳ Gated (see [plan.md](plan.md)) |

## Documentation

| Doc | Purpose |
|---|---|
| [assumption_validation.md](assumption_validation.md) | Assumption audit, interview guide, feature evidence classification |
| [requirements.md](requirements.md) | Functional/non-functional requirements with PRD traceability |
| [acceptance_criteria.md](acceptance_criteria.md) | Given/When/Then criteria per requirement |
| [plan.md](plan.md) | Milestone plan M0–M13 with exit gates |
| [architecture.md](architecture.md) | System architecture and ADRs |
| [database_design.md](database_design.md) | ER model, tables, migration strategy |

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
| `api/` | `pytest` | Tests |

CI runs all of the above on every push/PR ([.github/workflows/ci.yml](.github/workflows/ci.yml)).

## Deployment (skeleton)

- **API → Render:** [render.yaml](render.yaml) blueprint — connect the repo in Render, set `DATABASE_URL` (Supabase pooled connection string) and `CORS_ORIGINS` (the Vercel URL) in the dashboard.
- **Web → Vercel:** import the repo, set *Root Directory* to `web`, add env var `NEXT_PUBLIC_API_URL` (the Render URL).
- **Database → Supabase:** create a project; the connection string is used from M3 onward.

A full deployment guide is an M12/M13 deliverable.

## Environment variables

Every variable is documented in [`web/.env.example`](web/.env.example) and [`api/.env.example`](api/.env.example). Secrets are only ever provided via environment (SEC-7).
