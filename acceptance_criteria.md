# BrandFlow AI — Acceptance Criteria

**Milestone:** M0 · Criteria are written in Given/When/Then form and keyed to requirement IDs in `requirements.md`. Assumption-based features (Basis = A#) carry criteria for their **thin MVP version only**.

---

## 1. Authentication (FR-AUTH-1 … 6)

**AC-AUTH-1 — Signup**
- Given a visitor on /signup, when they submit a valid name, unique email, and compliant password, then an account is created, they are logged in, and land on brand creation (first login) — with the password stored only as a bcrypt hash.
- Given an email already in use, when submitted, then a clear inline error appears and no account is created.
- Given an invalid field (bad email format, short password), when the field loses focus, then a Zod-driven inline message appears and submit is prevented; the same rules are enforced by the API independently.

**AC-AUTH-2 — Login & session**
- Given valid credentials, when submitted, then the user receives a ≤15-min access token (memory) and a rotating refresh token (httpOnly Secure cookie) and reaches their default brand's dashboard.
- Given invalid credentials, then a generic "invalid email or password" error is shown (no user-existence leak).
- Given an expired access token and valid refresh cookie, when any API call is made, then the session refreshes transparently without user-visible logout.
- Given logout, then the refresh token is revoked server-side and protected routes redirect to login.

**AC-AUTH-3 — Protected routes & RBAC**
- Given an unauthenticated user requesting any app route, then they are redirected to /login and returned to the original destination after login.
- Given a Creator calling an approve endpoint (direct API call), then the API returns 403 and no state changes — for every action marked ✖ in the permission matrix (verified by API tests per role).
- Given a user who is not a member of brand X, when they request any brand-X resource by ID, then 404/403 is returned (no cross-tenant leakage).

**AC-AUTH-4 — Forgot password**
- Given a submitted email (existing or not), then the same confirmation message is shown; if the account exists, a single-use token valid 30 min is issued.
- Given a valid token, when a new compliant password is set, then old sessions' refresh tokens are revoked and login works with the new password only.
- Given a reused or expired token, then reset is refused with guidance to request a new link.
- Rate limiting: >5 forgot-password requests per email/IP within 15 min return 429.

## 2. Brand workspace (FR-BRAND-1 … 6)

**AC-BRAND-1 — Creation**
- Given a logged-in user, when they create a brand with name, industry, target audience, and tone of voice, then the brand exists, they are its Admin, and the brand switcher shows it.
- Given missing required fields, then inline errors block submission.
- Given the extended profile (mission, vision, personality, competitors, products, services, guidelines, positioning, USP, forbidden words, preferred CTAs) left empty, then brand creation and all content operations still work — completeness shows passively, nothing is gated.

**AC-BRAND-2 — Structured lists**
- Given forbidden words entered as chips/tags, then they persist as a list and are visible to the AI review; duplicates are rejected case-insensitively.

**AC-BRAND-3 — Membership**
- Given an Admin inviting an email with role Manager, when that person signs up (or already has an account), then they gain Manager access to exactly this brand.
- Given an Admin changing a member's role or removing them, then permissions take effect on next request, and the change appears in the activity log.
- Given the last Admin of a brand, then they cannot demote/remove themselves (explanatory error).

**AC-BRAND-4 — Scoping**
- Given a user in two brands, when they switch brands, then dashboard, content lists, analytics, and activity log show only the active brand's data.

## 3. Content management (FR-CONT-1 … 7)

**AC-CONT-1 — Create/edit/save**
- Given a Creator, when they create content with title, body, and type, then it is saved in Draft and appears in the brand's content list.
- Given type=Trend selected, then an expiry date/time field becomes required; past dates are rejected.
- Given edits in Draft or Revision Requested, then Save persists them and auto-save fires on field blur; navigating with unsaved changes warns first.
- Given content in In Review/Approved/Scheduled/Published, when an edit is attempted (UI or direct API), then it is blocked (UI disabled; API 409).

**AC-CONT-2 — Delete**
- Given a Draft's author, when they delete it, then it is soft-deleted, disappears from lists, and the deletion is in the activity log. A Creator cannot delete others' content; an Admin can delete any non-published item.

**AC-CONT-3 — Media**
- Given a jpg/png/webp/gif ≤10 MB, when attached, then upload progress shows, a preview renders, and the attachment persists with the item.
- Given an oversized or wrong-type file, then a clear client error appears and the server independently rejects it.

**AC-CONT-4 — Assignment & lists**
- Given a Manager assigning two members, then both see the item under "My work" and the assignment is logged.
- Given the content list, then it filters by status/type/assignee and sorts by priority (default), updated date, and expiry; pagination works past 20 items; loading, error, and empty states all render.

## 4. Approval workflow (FR-APPR-1 … 8) — validated core

**AC-APPR-1 — Transitions**
- Given a Draft with title and body, when the author submits for review, then status becomes In Review, a version snapshot is captured, and the AI review is triggered.
- Given a Trend draft without a future expiry, when submitted, then submission is refused with an explanatory message.
- Given In Review, a Manager can Approve, Request Revision (note required), or Reject (note required); each records an approval event. A note-less revision/rejection attempt is refused.
- Given Revision Requested, the author can edit and resubmit; a new version snapshot is created.
- Given Approved, a Manager can set a schedule (→ Scheduled) or publish immediately (→ Published); a Scheduled item can be marked Published at/after its time.
- Given any illegal transition attempted via direct API (e.g., Draft → Published, Rejected → Approved), then 409 is returned and nothing changes — the full legal-transition matrix is covered by API tests.

**AC-APPR-2 — History, comments, versions**
- Given an item with three transitions, then Approval History shows all three in order with actor, timestamp, from → to, and note.
- Given any brand member commenting, then the comment appears in the item's single thread without page reload (optimistic, reconciled with server), and is logged.
- Given two submissions of the same item, then Version History lists v1 and v2 with author/date, and each opens read-only with its own content and its own AI review.

## 5. Trend priority (FR-TREND-1 … 5)

- Given a Trend item expiring in 30 hours, then lists/detail/dashboard show a live countdown; under 24 hours the item renders as escalated (visual flag + dashboard alert panel entry + activity-log entry).
- Given priority scores, then a Trend item near expiry ranks above a fresh Campaign item, which ranks above Evergreen, in the default queue sort; the score's tooltip explains the formula.
- Given an expired unpublished Trend item, then it is marked expired, drops out of active queues by default, and can be found via an "expired" filter.

## 6. AI brand review (FR-AI-1 … 4) — advisory only

- Given submit-for-review with a configured AI provider, then within 30 s the version has six 0–100 scores, findings, and 3–5 suggestions; a pending state shows meanwhile.
- Given brand forbidden word "cheap" and a body containing "cheap", then the review flags it with the exact word — **even if the LLM call fails** (deterministic check).
- Given AI provider failure/timeout, then the item remains In Review and approvable, the panel shows "AI review unavailable" with a retry, and deterministic findings still display. **At no point does any score gate submission or approval.**
- Given the mock provider in dev/test, then the pipeline runs end-to-end without external calls (verified in API tests).

## 7. Dashboard (FR-DASH-1 … 3)

- Given a Manager on the dashboard, then they see: pending-approvals queue sorted by priority, rolling-30-day average approval time, active trend items with countdowns, escalation alerts, recent published items, and open revision requests — each card with loading/empty/error states.
- Given a Creator, then their dashboard leads with assigned work and their revision requests, and hides the approval queue.
- Given at least one AI-reviewed item in the last 30 days, then Brand Score and Originality Score show as averages; otherwise an empty state explains how scores appear.

## 8. Analytics & activity log (FR-ANLT-1, 2; FR-LOG-1, 2)

- Given approval events over the selected period (7/30/90 d), then analytics shows average approval time, per-approver mean time-in-review with longest-waiting items (bottlenecks), revision count stats, publishing speed, and Trend on-time publish rate — labeled exactly as "published before expiry".
- Given fewer than 3 completed approvals in period, then honest empty/insufficient-data states render instead of misleading charts.
- Given any state transition, comment, edit, deletion, member change, or AI completion, then an immutable activity-log row exists (actor, action, entity, timestamp); Managers/Admins can filter by user/action/date with pagination; Creators receive 403 on the log endpoint.

## 9. Non-functional acceptance (NFR-1 … 9, SEC-1 … 8)

- `tsc --noEmit` and ESLint (with `no-explicit-any` as error) pass with zero errors in CI.
- Axe automated a11y scan reports no critical/serious violations on: login, dashboard, content editor, review detail; the approve flow is completable by keyboard alone.
- Viewport 360 px: no horizontal scroll on core flows; touch targets ≥44 px.
- Login endpoint: >10 attempts/min/IP returns 429. All API error responses use a consistent envelope; no stack traces leak in production.
- E2E critical journey passes: signup → create brand → invite member → create trend content → submit → AI review renders → request revision → resubmit → approve → schedule → publish → verify analytics and activity log reflect it.
