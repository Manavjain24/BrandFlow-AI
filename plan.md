# BrandFlow AI — Delivery Plan

**Milestone model:** exactly as mandated by the PRD — build in gated milestones M0–M13, **STOP and WAIT for explicit approval after each**. After every milestone, run a Staff-Engineer-style review (performance, security, accessibility, architecture, maintainability) and refactor before requesting approval.

**Validation thread:** interviews from `assumption_validation.md` §5 run in parallel with M1–M6. Milestones M7, M8, and M10 begin with a **re-scope checkpoint** — if their underlying assumptions were invalidated by then, the thin scope shrinks further per the decision rules in that document.

---

## Milestone map

| M | Name | Key deliverables | Depends on | Exit gate (in addition to WAIT) |
|---|------|------------------|-----------|--------------------------------|
| **M0** | Requirement analysis, planning, architecture, database | `assumption_validation.md`, `requirements.md`, `acceptance_criteria.md`, `plan.md`, `architecture.md`, `database_design.md` | — | Docs internally consistent; every feature traceable to PRD; approval received |
| **M1** | Project setup | Monorepo `web/` + `api/`; Next.js App Router + strict TS + Tailwind + shadcn/ui + TanStack Query + RHF + Zod scaffold; FastAPI + SQLAlchemy + Alembic scaffold; ESLint/Prettier/ruff; CI (lint + typecheck + test); `.env.example` both sides; health endpoint; deployed skeleton (Vercel + Render + Supabase) proving the pipe works end-to-end | M0 | CI green; skeleton reachable in prod; README quick-start works from clean clone |
| **M2** | Authentication | FR-AUTH-1…6, SEC-1…4: signup, login, JWT + rotating refresh cookie, protected routes/middleware, forgot password, logout, rate limiting on auth | M1 | AC-AUTH-1…4 pass; API tests for token lifecycle & rate limits |
| **M3** | Database | Full schema per `database_design.md` via Alembic migrations; SQLAlchemy models; seed script (demo brand, users per role, sample content) | M2 | Migrations up/down clean on fresh Supabase; constraints verified by tests |
| **M4** | Brand workspace | FR-BRAND-1…6: brand CRUD, required-core + optional extended profile, structured forbidden words/CTAs, membership & roles, brand switcher, per-brand RBAC enforcement | M3 | AC-BRAND-1…4 pass; cross-tenant isolation API tests pass |
| **M5** | Content CRUD | FR-CONT-1…7: editor, drafts + autosave, media upload (Supabase Storage), assignment, list with filters/sort/pagination, soft delete | M4 | AC-CONT-1…4 pass; loading/error/empty states reviewed |
| **M6** | Approval workflow | FR-APPR-1…8: server-side state machine, review actions with notes, approval history, comments, version snapshots, schedule/publish; activity log (FR-LOG-1) wired to all events | M5 | AC-APPR-1…2 + log criteria pass; full transition matrix covered by API tests |
| **M7** | Trend priority | ⚠ *Re-scope checkpoint (A4, A10, A14)*. FR-TREND-1…5: expiry, countdown, priority formula + default sort, escalation flag + dashboard alert panel, expired handling | M6 | AC §5 passes; formula unit-tested |
| **M8** | AI brand review | ⚠ *Re-scope checkpoint (A6, A7)*. FR-AI-1…4: provider interface + mock, deterministic checks (forbidden words, CTA), LLM scoring + suggestions, per-version storage, advisory-only UI, graceful degradation | M6 (M7 independent) | AC §6 passes incl. provider-failure path; rate limit on trigger |
| **M9** | Dashboard | FR-DASH-1…3: role-aware dashboard, queue, KPIs, trend/escalation panel, brand & originality scores | M7, M8 | AC §7 passes; p95 dashboard API < 500 ms on seeded data |
| **M10** | Analytics | ⚠ *Re-scope checkpoint (A11)*. FR-ANLT-1…2 computed from approval events; period selector; honest empty states | M6 | AC §8 analytics criteria pass; queries indexed (verified with EXPLAIN on seed volume) |
| **M11** | Testing | Close gaps to NFR-9: unit (state machine, priority, score aggregation), API (auth, RBAC, transitions, tenancy), E2E critical journey (Playwright); coverage report | M9, M10 | Critical journey green in CI; a11y scan (axe) clean on key pages |
| **M12** | Deployment | Production hardening: Vercel + Render + Supabase config, env documentation, CORS, security headers, migration-on-deploy strategy, uptime check, seed for demo | M11 | Prod smoke test of critical journey; SEC-1…8 checklist audited |
| **M13** | Documentation | README, architecture doc (updated as-built), ER diagram, API docs (OpenAPI + usage guide), deployment guide, contribution guide, environment guide | M12 | A newcomer can clone → run → deploy following docs alone |

---

## Re-scope checkpoint log

- **M10 (A11), 2026-07-14:** No interviews run yet, so A11 (do managers *act* on bottleneck analytics, or just report with them?) remains unvalidated. Per the decision rule, M10 shipped the thin operational version: metrics computed as a free by-product of the M6 approval-event spine (no new capture), a period selector, and honest empty/insufficient-data states (a below-3-approvals note rather than misleading averages). No custom report builder, no scheduled exports, no leadership-reporting surface — those wait until interviews show managers pull data *out* to act on it. The bottleneck view is deliberately operational (per-approver mean time-in-review + longest-waiting-now) so it drives the next decision in-app, matching A11's optimistic reading; if interviews show reporting-out is the real job, the same event-stream queries feed an export with no recompute. Trend success is labelled honestly as **on-time publish rate** (A15), never "trend performance".

- **M8 (A6/A7), 2026-07-14:** Assumptions unvalidated (no interviews yet) → shipped the leanest defensible AI review per the decision rule. The load-bearing value is the **deterministic layer** (forbidden-word hits, missing-CTA flag, Flesch readability) which always runs and persists even when the LLM fails; the six subjective scores are **advisory only and never gate approval** (FR-AI-3, the A6 guardrail). Findings are rendered *before* and as prominently as the score gauges (A7 — concrete flags over numbers). Provider sits behind an interface (Mock default, Claude adapter optional); if interviews invalidate A6, minimal path is to drop the LLM scores and keep the deterministic checks — no rework of callers. Advisory guarantee is enforced structurally: run_review catches every provider exception and cannot roll back the submit transition.

- **M7 (A4/A10/A14), 2026-07-13:** No user interviews have been run yet, so the underlying assumptions remain *unvalidated* rather than invalidated. Per the validation doc's decision rule ("build the leanest defensible version, freeze depth until interviews say otherwise"), M7 shipped exactly the thin scope: a transparent priority formula (type weight + 72h urgency ramp) computed at read time and isolated in one pure module so it collapses to a deadline sort by deletion if A10 fails; in-app countdown + escalation only. **A14 carry-forward:** email escalation and continuous (drift-into-window) escalation logging are deferred to M12's scheduler — the same place email lands — with escalation-at-submit logged now. Revisit before any further investment in priority tuning.

## Sequencing rationale

- **Auth before schema (M2 < M3):** M2 needs only `users` + token tables (created in M2's own migration); M3 then lays down the full domain schema once brand/content design is stable. This keeps M2 demonstrable early, which the trial rubric rewards.
- **Approval workflow (M6) is the depth investment** — it is the validated core (P1, P2, P4). Everything downstream (trend, AI, dashboard, analytics) reads from the approval-event stream, so M6's event model is the load-bearing design.
- **M7 and M8 are deliberately independent of each other** so either can be re-scoped by validation findings without blocking the other.
- **Analytics (M10) costs little** because M6 records immutable approval events; analytics is queries + presentation, not new data capture.

## Risk register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| A3/A14 invalid — users never see in-app alerts | Medium | Core P3/P4 value missed | Notification abstraction in architecture; email adapter is a small post-MVP add |
| A6 invalid — AI scores ignored | Medium | M8 effort wasted | Thin scope; deterministic checks deliver value regardless; advisory-only caps damage |
| A8 valid — agencies need client approval | Medium-High | Product gap for primary segment | Documented as known gap; state machine designed so an extra reviewing state can be added without migration pain (transitions in code, status enum extensible) |
| LLM latency/cost on every submission | Medium | Slow reviews, cost creep | Async trigger, cached per version, rate-limited, mock in dev |
| Free-tier cold starts (Render) | High | Demo feels broken | Health-check warm-up ping; documented in deployment guide; loading states everywhere |
| Scope creep across 13 milestones | High | Trial never finishes | MoSCoW enforced: Coulds cut first; gated WAIT after each milestone forces review |

## Working agreements

- No application code before M0 approval (this gate).
- Every PR/commit message references FR/NFR/SEC IDs.
- Definition of Done per milestone = its exit gate + staff-engineer review notes recorded + refactors applied.
- Anything discovered mid-milestone that isn't traceable to the PRD goes to a backlog note, not into scope.
