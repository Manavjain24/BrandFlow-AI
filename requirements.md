# BrandFlow AI — Requirements Specification

**Milestone:** M0
**Source of truth:** Digital Heroes Full Stack Developer Trial Handbook (treated as the official PRD)
**Companion documents:** `assumption_validation.md` (evidence basis), `acceptance_criteria.md`, `architecture.md`, `database_design.md`, `plan.md`
**Date:** 2026-07-12

---

## 1. Product overview

BrandFlow AI is a SaaS application for marketing teams and agencies that centralizes content creation, review, and approval. Its core value proposition (per the PRD): **help companies publish better content faster while protecting brand identity** — not produce more content.

The validated core (see `assumption_validation.md` §4) is the approval workflow, centralized feedback, and trend-deadline visibility. AI review and extended brand profiling are mandated by the PRD but assumption-heavy; they are specified here in their leanest defensible form.

### Traceability conventions

- **FR-\<MODULE\>-\<n\>** — functional requirement
- **NFR-\<n\>** / **SEC-\<n\>** — non-functional / security requirement
- **Trace** — the handbook section mandating the requirement
- **Basis** — evidence classification: `P1–P6` (stated pain point), `A#` (assumption, defined in assumption_validation.md §3), `INFRA` (enabling infrastructure)
- **Priority** — MoSCoW. Rule from validation doc: assumption-based features cap at *Should*.

### Pain points (from the PRD problem statement)

P1 slow approvals · P2 manager bottlenecks · P3 trend content expires · P4 fragmented feedback · P5 competitor copying / weak brand identity · P6 no intelligent content-ops workflow

---

## 2. Personas

| Persona | Maps to PRD target users | Primary jobs | Role in app |
|---|---|---|---|
| **Priya, Content Creator** | Content Writers, Social Media Managers | Draft content, respond to feedback, hit trend windows | Creator |
| **Marco, Creative Manager** | Creative Managers, Brand Managers | Review queue fast, give feedback once in one place, protect the brand | Manager |
| **Sara, Agency Owner / Founder** | Marketing Agencies, Founders | Multiple brands, team oversight, prove speed to clients | Admin |

---

## 3. Functional requirements

### 3.1 Authentication & access (AUTH)

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-AUTH-1 | Users can sign up with name, email, password. Email is unique; password min 8 chars with complexity validated by Zod (client) and Pydantic (server). | AUTH: Signup | INFRA | Must |
| FR-AUTH-2 | Users can log in with email + password and receive a short-lived JWT access token (≤15 min) plus a rotating refresh token in an httpOnly, Secure, SameSite cookie. | AUTH: Login, JWT | INFRA | Must |
| FR-AUTH-3 | All app routes and API endpoints except auth/public pages require a valid access token; unauthenticated users are redirected to login preserving the intended destination. | AUTH: Protected Routes | INFRA | Must |
| FR-AUTH-4 | Access is role-based **per brand**: Admin, Manager, Creator (see §3.9 permission matrix). A user's role can differ across brands. | AUTH: Role Based Access | INFRA + A9 | Must |
| FR-AUTH-5 | Forgot-password: user requests a reset link by email; a single-use, time-limited (30 min) token allows setting a new password. The request endpoint responds identically whether or not the email exists. | AUTH: Forgot Password | INFRA | Must |
| FR-AUTH-6 | Users can log out; logout revokes the refresh token server-side. | AUTH (implied by JWT lifecycle) | INFRA | Must |

### 3.2 Brand Workspace (BRAND)

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-BRAND-1 | An authenticated user can create a brand. **Required at creation:** name, industry, target audience, tone of voice. The creator becomes the brand's Admin. | BRAND WORKSPACE: Create Brand, Industry, Target Audience, Tone of Voice | P5 (partial) | Must |
| FR-BRAND-2 | A brand profile holds the optional extended fields: mission, vision, brand personality, competitors, products, services, brand guidelines, brand positioning, USP, forbidden words, preferred CTAs. All optional, editable any time, presented via progressive disclosure. Missing fields never block content creation. | BRAND WORKSPACE (all listed fields) | A5 | Should |
| FR-BRAND-3 | Forbidden words and preferred CTAs are stored as structured lists (not free text) so the AI review can check them deterministically. | BRAND: Forbidden Words, Preferred CTAs | A5, A7 | Should |
| FR-BRAND-4 | Admins can invite users to a brand by email and assign/change their role; invited users joining via signup land in the brand with the assigned role. Admins can remove members. | CONTENT: Assign Team Members (prerequisite), AUTH: RBAC | INFRA + A9 | Must |
| FR-BRAND-5 | Users see a brand switcher listing all brands they belong to; all content, dashboards, and analytics are scoped to the active brand. | BRAND WORKSPACE (multi-brand implied by agency target user) | INFRA + A12 | Must |
| FR-BRAND-6 | Brand profile completeness is shown as a passive indicator (e.g., "7 of 15 fields"), never as a gate. | — (mitigation for A5) | A5 | Could |

### 3.3 Content management (CONT)

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-CONT-1 | Creators (and above) can create a content item with title, body (rich-text-lite: paragraphs, bold/italic, lists, links), content type (Evergreen / Campaign / Trend), and target channel label. New items start in **Draft**. | CONTENT: Create, Draft; TREND: Content Type | INFRA / P3 | Must |
| FR-CONT-2 | Content can be edited while in Draft or Revision Requested. Edits in other states are blocked server-side (see FR-APPR-2). | CONTENT: Edit | INFRA | Must |
| FR-CONT-3 | Content can be deleted (soft delete) by its author while in Draft, or by an Admin in any non-published state. Deletion is recorded in the activity log. | CONTENT: Delete | INFRA | Must |
| FR-CONT-4 | Drafts save explicitly ("Save") and auto-save on field blur; unsaved-changes state is visible and navigation away warns. | CONTENT: Save | INFRA | Must |
| FR-CONT-5 | Users can attach media files (images ≤10 MB; jpg/png/webp/gif) to a content item; attachments preview in the editor and review views. | CONTENT: Attach Media | INFRA | Must |
| FR-CONT-6 | One or more team members can be assigned to a content item; assignees see it in a "My work" filter. | CONTENT: Assign Team Members | INFRA + A9 | Must |
| FR-CONT-7 | Content list supports filtering by status, type, assignee, and sorting by priority (default), updated date, and expiry. | DASHBOARD/TREND (implied) | P1, P3 | Must |

### 3.4 Approval workflow (APPR) — validated core

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-APPR-1 | Content moves through the states **Draft → In Review → (Approved \| Revision Requested \| Rejected)**; Approved → **Scheduled → Published** or directly → Published. Revision Requested returns to editing and can be resubmitted to In Review. Rejected is terminal (item may be duplicated into a new draft). | APPROVAL WORKFLOW (all states) | **P1, P2** | Must |
| FR-APPR-2 | State transitions are enforced server-side by a single state-machine module: only legal transitions, only by permitted roles (§3.9). Illegal transitions return 409 with an explanatory error. | APPROVAL WORKFLOW | P1 | Must |
| FR-APPR-3 | Submitting for review requires non-empty title and body; for Trend items, an expiry date in the future. | APPROVAL / TREND | P3 | Must |
| FR-APPR-4 | Managers/Admins act on items in review: Approve, Request Revision (mandatory note), or Reject (mandatory note). | APPROVAL WORKFLOW | **P1, P2** | Must |
| FR-APPR-5 | Every transition is recorded as an immutable approval event (who, when, from → to, note) and displayed as the item's **Approval History** timeline. | APPROVAL: Approval History | **P1, P4** | Must |
| FR-APPR-6 | Any brand member can comment on a content item; comments are a flat chronological thread on the item, visible alongside the content — the single home for feedback. | APPROVAL: Comments | **P4** | Must |
| FR-APPR-7 | Each submit-for-review captures an immutable **version snapshot** (title, body, attachments manifest). Versions are listed with number, author, and date; opening a version shows its full content. No visual diff in MVP. | APPROVAL: Version History | A13 | Should |
| FR-APPR-8 | Approved content can be given a scheduled date/time (state: Scheduled). At/after that time it can be marked Published (manual action in MVP — no automatic publishing to external platforms). | APPROVAL: Scheduled, Published | P1 | Must |

### 3.5 Trend priority (TREND)

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-TREND-1 | Trend-type content requires an expiry date/time; Evergreen and Campaign do not (Campaign may optionally have one). | TREND: Expiry Date | **P3** | Must |
| FR-TREND-2 | Unexpired Trend content displays a live countdown (days/hours to expiry) in lists, detail view, and dashboard. | TREND: Countdown | **P3** | Must |
| FR-TREND-3 | Every content item has a **priority score** computed by a transparent formula: type weight (Trend 50 / Campaign 30 / Evergreen 10) + urgency bonus scaling to +50 as expiry approaches. The formula is documented in-app (tooltip) and is the default sort of review queues. | TREND: Priority Score | A10 | Should |
| FR-TREND-4 | Trend content still in Draft/In Review within 24h of expiry is flagged **escalated**: highlighted in lists, surfaced in a dashboard alert panel for Managers/Admins, and recorded in the activity log. In-app only for MVP (see A14). | TREND: Escalation Alert | A14 | Should |
| FR-TREND-5 | Expired, unpublished Trend content is visually marked expired and excluded from active queues by default (recoverable via filter). | TREND (implied) | P3 | Should |

### 3.6 AI brand review (AI) — advisory only

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-AI-1 | On each submit-for-review, an AI review runs against the version snapshot and the brand profile, producing 0–100 scores for: Brand Consistency, Originality, Tone Match, Readability, CTA Quality, Audience Match. | AI BRAND REVIEW (all six scores) | A6 | Should |
| FR-AI-2 | Alongside scores, the review returns **concrete findings**: forbidden-word hits (deterministic, rule-based — always runs even if the LLM call fails), missing/weak CTA vs. preferred CTAs, and 3–5 short improvement suggestions. Findings are displayed with equal or greater prominence than scores. | AI: AI Suggestions; BRAND: Forbidden Words, Preferred CTAs | A6, A7 | Should |
| FR-AI-3 | AI review is **advisory**: it never blocks submission or approval, and approvers act regardless of scores. Failure of the AI provider degrades gracefully (item proceeds; review marked unavailable; deterministic checks still shown). | — (design decision from validation) | A6 | Must* |
| FR-AI-4 | Reviews are stored per version; resubmission produces a new review. The AI provider sits behind a service interface with a mock implementation for dev/test. | AI BRAND REVIEW; TESTING | A6 | Should |

\* FR-AI-3 is *Must* because it is a guardrail, not a feature: it caps the blast radius of assumption A6.

### 3.7 Dashboard (DASH)

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-DASH-1 | Brand dashboard shows: pending approvals count + queue (priority-sorted), average approval time (rolling 30 days), active trend content with countdowns, recently published items, and open revision requests. | DASHBOARD: Pending Approvals, Approval Time, Trend Content, Published Content, Revision Requests | **P1, P2, P3** | Must |
| FR-DASH-2 | Dashboard shows brand-level Brand Score and Originality Score as simple averages of AI review scores over the last 30 days, with an empty state when no reviews exist. | DASHBOARD: Brand Score, Originality Score | A6 | Should |
| FR-DASH-3 | Dashboard content is role-aware: Managers/Admins see the approval queue and escalations first; Creators see their assigned work and revision requests first. | DASHBOARD (implied by roles) | P2 | Should |

### 3.8 Analytics (ANLT) & activity log (LOG)

| ID | Requirement | Trace | Basis | Priority |
|---|---|---|---|---|
| FR-ANLT-1 | Analytics page shows, per brand and selectable period (7/30/90 days): average approval time (submit → approve), approval bottlenecks (mean time-in-review per approver, longest-waiting items), revision count per item (avg + distribution), and publishing speed (create → publish). All computed from approval events. | ANALYTICS: Average Approval Time, Approval Bottlenecks, Revision Count, Publishing Speed | **P1, P2** + A11 | Should |
| FR-ANLT-2 | Trend success is reported as **on-time publish rate**: % of Trend items published before expiry. | ANALYTICS: Trend Success | A15 | Should |
| FR-LOG-1 | Every material action — create/edit/delete, every state transition, every comment, member/role change, AI review completion — is appended to an immutable per-brand activity log (actor, action, entity, timestamp). | ACTIVITY LOG (all bullets) | INFRA / P4 | Must |
| FR-LOG-2 | The activity log is viewable by Managers/Admins, filterable by user, action type, and date, paginated. | ACTIVITY LOG | INFRA | Should |

### 3.9 Permission matrix (FR-AUTH-4 detail)

| Action | Creator | Manager | Admin |
|---|---|---|---|
| Create/edit own content, submit for review | ✔ | ✔ | ✔ |
| Edit others' content | ✖ | ✔ | ✔ |
| Comment | ✔ | ✔ | ✔ |
| Approve / request revision / reject | ✖ | ✔ | ✔ |
| Schedule / publish | ✖ | ✔ | ✔ |
| Delete content (draft, own) | ✔ | ✔ | ✔ |
| Delete any non-published content | ✖ | ✖ | ✔ |
| Edit brand profile | ✖ | ✔ | ✔ |
| Manage members & roles | ✖ | ✖ | ✔ |
| View dashboard / analytics | ✔ (own scope) | ✔ | ✔ |
| View activity log | ✖ | ✔ | ✔ |

---

## 4. Non-functional requirements

| ID | Requirement | Trace |
|---|---|---|
| NFR-1 | TypeScript strict mode; `any` forbidden (ESLint `@typescript-eslint/no-explicit-any` as error). | NFR: Strict TypeScript, No any |
| NFR-2 | Feature-based architecture: code organized by domain feature (auth, brand, content, approval, …) with shared UI primitives; components and hooks reusable across features. | NFR: Feature Based Architecture, Reusable Components/Hooks |
| NFR-3 | Responsive from 360 px to desktop; core flows fully usable on mobile. | NFR: Responsive |
| NFR-4 | WCAG 2.1 AA: semantic HTML, keyboard operability, visible focus, form labels + error association, 4.5:1 contrast, status changes announced via live regions. | NFR: Accessibility WCAG AA |
| NFR-5 | Every data surface implements loading (skeletons), error (retry affordance), and empty (guidance + CTA) states. | NFR: Loading/Error/Empty States |
| NFR-6 | Optimistic UI for low-risk mutations (comments, assignment); server-confirmed transitions for state changes (approve/reject) with pending indicators. | NFR: Optimistic UI |
| NFR-7 | SEO for public pages (landing, login): metadata API, OpenGraph, sensible titles. App pages are noindex. | NFR: SEO |
| NFR-8 | Performance: API p95 < 500 ms for list endpoints (paginated, indexed); frontend LCP < 2.5 s on landing; TanStack Query caching to avoid redundant fetches. | NFR: Performance |
| NFR-9 | Unit tests (state machine, priority formula, utils), API tests (auth, RBAC, transitions), and critical-journey E2E (signup → brand → content → approve → publish). | TESTING (all) |

## 5. Security requirements

| ID | Requirement | Trace |
|---|---|---|
| SEC-1 | Passwords hashed with bcrypt (the `bcrypt` library directly — passlib is unmaintained and incompatible with bcrypt ≥ 4.1); never logged or returned. | SECURITY: Password Hashing |
| SEC-2 | JWT access tokens ≤15 min expiry, HS256 with strong secret from env; refresh tokens rotating, stored hashed, revocable, in httpOnly Secure SameSite=strict cookies. | SECURITY: JWT |
| SEC-3 | Rate limiting on auth endpoints (login, signup, forgot-password) and AI review trigger. | SECURITY: Rate Limiting |
| SEC-4 | All input validated at both edges: Zod (client) and Pydantic (server); server is authoritative. | SECURITY: Validation |
| SEC-5 | Every brand-scoped endpoint verifies membership + role server-side (no trust in client-sent brand IDs). | SECURITY: Role Based Access |
| SEC-6 | All DB access through SQLAlchemy ORM/parameterized queries; no string-built SQL. | SECURITY: Parameterized Queries |
| SEC-7 | All secrets (DB URL, JWT secret, AI API key) via environment variables; `.env.example` documented; secrets never committed. | SECURITY: Environment Variables |
| SEC-8 | Media uploads validated by MIME + size; served via storage URLs, not the API process. | SECURITY (derived) |

---

## 6. Explicitly out of scope for MVP

| Item | Reason |
|---|---|
| Publishing to social platforms (APIs) | Not in PRD; "Published" is a workflow state |
| Slack/WhatsApp/email notification integrations | Pending A3/A14 validation — first post-MVP candidate |
| External client-approver role | Pending A8 validation — highest-impact known gap for agencies |
| AI content *generation* / auto-rewrite | PRD specifies review, not generation; contradicts value prop ("better, not more") |
| Real-time collaborative editing | High complexity, no PRD trace |
| Billing/subscriptions | Not in PRD |
| Custom roles/permissions | A9 says three roles suffice until proven otherwise |

## 7. Open questions carried into validation

The interview plan in `assumption_validation.md` §5 must answer, before M7/M8/M10 are built at depth: A2 (root cause of delay), A3 (channel-switching), A6/A7 (AI score trust and format), A8 (client approval step), A14 (alert channel). Each of those milestones opens with a re-scope checkpoint in `plan.md`.
