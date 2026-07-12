# BrandFlow AI — Assumption Validation & Interview Guide

**Milestone:** M0 (pre-specification)
**Status:** Awaiting stakeholder review
**Date:** 2026-07-12
**Rule applied:** *Prefer solving validated problems over adding speculative features.*

---

## 1. Purpose

Before the product specification is finalized, this document separates what we **know** (pain points stated in the Digital Heroes Trial Handbook problem statement) from what we **assume** (solution mechanics we invented to address those pains). Every assumption gets an ID, a risk rating, and a validation plan. Every MVP feature is classified by its evidence basis. The interview guide in §5 is designed to be run with 8–12 marketing professionals before (or in parallel with) early milestones, so findings can re-scope later milestones (M7 Trend Priority, M8 AI Review, M10 Analytics are the most exposed).

**An honest caveat:** the handbook's problem statement is itself a claim, not field research. We treat P1–P6 below as *directionally validated* (they are the PRD and they match well-documented industry pain), but interviews should still test their frequency and severity — especially P5 and P6, which are the vaguest.

---

## 2. Evidence baseline — pain points from the handbook

| ID | Pain point (verbatim from PRD) | Confidence |
|----|-------------------------------|------------|
| P1 | Content approvals take too long | High — stated pain, common industry complaint |
| P2 | Managers become bottlenecks | High — stated pain |
| P3 | Trend-sensitive content expires before approval | Medium-High — stated pain, but frequency unknown |
| P4 | Feedback is fragmented across WhatsApp, Slack and email | High — stated pain, universally reported |
| P5 | Teams copy competitors instead of building original brands | Medium — stated, but is it a *felt* pain or an observer's diagnosis? |
| P6 | There is no intelligent workflow for content operations | Low-Medium — this is a solution-shaped statement, not a pain |

---

## 3. Assumption inventory

Risk = (impact on product if wrong) × (uncertainty). **Critical** assumptions can invalidate a whole feature area or the adoption model; validate these first.

### 3.1 Problem assumptions

| ID | Assumption | Risk | If wrong → |
|----|-----------|------|------------|
| A1 | Approval delays are frequent (weekly+) and long enough (>24h) that teams can attribute real lost opportunities to them | **Critical** | The core value proposition weakens; product becomes a nice-to-have content tracker |
| A2 | The root cause of slow approvals is manager *availability and visibility* (they don't see the queue, forget, are overloaded) — not poor content quality or unclear briefs | **Critical** | If the cause is quality, the fix is briefing/AI pre-review, not queues and alerts; workflow features won't move the metric |
| A4 | Trend-content expiry happens often enough to justify a dedicated content type with expiry, countdown and escalation | High | Trend Priority (M7) shrinks to a simple "due date" field |
| A8 | A single linear approval chain (creator → one internal approver) matches real workflows | High | Agencies typically add an *external client approval* step; missing it makes the product unusable for the primary target segment (marketing agencies) |
| A12 | Agencies and in-house teams have similar-enough approval workflows to serve with one product surface | Medium | Need a beachhead segment choice; agency needs (clients, multi-brand) would dominate the roadmap |

### 3.2 Solution assumptions

| ID | Assumption | Risk | If wrong → |
|----|-----------|------|------------|
| A3 | Teams will move review conversations out of WhatsApp/Slack/email into a new dedicated tool, *without* integrations in v1 | **Critical** (adoption) | P4 is not solved — feedback stays fragmented and BrandFlow becomes one more channel. Slack/WhatsApp notification integration becomes a must-have, not a later phase |
| A5 | Marketers can and will codify brand identity into ~15 structured fields (forbidden words, preferred CTAs, personality, positioning, USP…) during onboarding, and maintain them | High | Brand Workspace becomes an onboarding wall; AI review (which depends on this data) degrades. Mitigation designed in: all fields beyond a small core are optional |
| A6 | Approvers will trust AI scores enough to use them as decision input, and scores *reduce* review time rather than add noise | **Critical** (for M8) | AI Review becomes decorative; investment should go to workflow speed instead |
| A7 | Numeric 0–100 scores across six dimensions are more actionable than concrete binary flags (e.g., "contains forbidden word 'cheap'") | Medium | Redesign AI output as checklist findings rather than gauges |
| A9 | Three per-brand roles (Admin, Manager/approver, Creator) cover real team structures | Medium | Role model rework; possible "external reviewer" role (ties to A8) |
| A10 | A computed priority score changes what reviewers open first (vs. just sorting by deadline) | Medium | Replace score with plain deadline sort; drop the formula |
| A11 | Managers will *act* on bottleneck analytics (vs. using them only for leadership reporting) | Medium | Analytics pivots from operational dashboards to periodic report exports |
| A13 | Reviewers need full version history with comparison, not just latest version + comment thread | Low | Keep version snapshots (cheap, required by PRD) but skip diff UI |
| A14 | In-app escalation alerts are seen in time to matter for expiring trend content | High (ties to A3) | Escalation must reach email at minimum, or the P3 fix fails exactly when it matters |
| A15 | "Trend success" can be meaningfully measured inside the tool (published-before-expiry rate) without social-platform integrations | Low | Metric is relabeled honestly ("on-time publish rate") — already our plan |

---

## 4. Feature classification — pain point vs. assumption

Three categories:

- **PAIN** — directly traceable to a stated pain point P1–P6. Build with full depth.
- **INFRA** — enabling infrastructure; required for any version of the product regardless of validation. Build to production quality but with zero speculative extras.
- **ASSUMPTION** — a solution mechanic resting on one or more A-numbers. The handbook mandates these features, so they stay in scope — but each gets the *leanest defensible implementation* plus a designed escape hatch, and its depth is frozen until interviews say otherwise.

| Feature (handbook section) | Basis | Classification | Scope stance for MVP |
|---|---|---|---|
| Signup / Login / JWT / Protected routes / Forgot password | — | **INFRA** | Standard, production-grade |
| Role-based access (Admin / Manager / Creator per brand) | P2 (partial) | **INFRA** + A9 | Three roles only; no custom roles |
| Brand: name, industry, target audience, tone of voice | P5 | **PAIN** (partial) | Required at brand creation — minimal viable brand profile |
| Brand: mission, vision, personality, competitors, products, services, guidelines, positioning, USP, forbidden words, preferred CTAs | P5 (weak) | **ASSUMPTION** (A5) | All optional, progressive disclosure, editable later; never block content creation on missing brand fields |
| Content create / edit / delete / draft / save | P1 (enabler) | **INFRA** | Standard CRUD with autosave-on-blur, no realtime collab |
| Attach media | — | **INFRA** | Single-file upload to Supabase Storage; no image editing |
| Assign team members | P2 (enabler) | **INFRA** + A9 | Simple multi-assign; no workload balancing |
| Approval states (Draft → Review → Revision Requested / Approved / Rejected → Scheduled → Published) | **P1, P2** | **PAIN** | Core of the product — full depth, strict server-side state machine |
| Approval history | **P1, P4** | **PAIN** | Full event log per content item |
| Comments on content | **P4** | **PAIN** | Full depth — this is the "replace WhatsApp threads" surface; flat thread, no rich-text/emoji reactions in v1 |
| Version history | P4 (partial) | **ASSUMPTION** (A13) | Snapshot on each submit-for-review; list view only, no visual diff |
| Content types (Evergreen / Campaign / Trend) | **P3** | **PAIN** | Enum on content |
| Trend expiry date + countdown | **P3** | **PAIN** | Full depth |
| Priority score | P3 (weak) | **ASSUMPTION** (A10) | Simple transparent formula (type weight + urgency); displayed, used for default sort; no ML, no tuning UI |
| Escalation alert | P3 | **ASSUMPTION** (A14) | In-app banner + dashboard flag when trend content in review crosses urgency threshold; email escalation listed as first post-validation upgrade |
| AI scores (brand consistency, originality, tone match, readability, CTA quality, audience match) | P5, P6 (weak) | **ASSUMPTION** (A6, A7) | **Advisory only — never blocks or gates approval.** Runs on submit-for-review. Scores shown with the concrete findings that produced them (e.g., forbidden word hits), so value survives even if gauges don't |
| AI suggestions | P6 (weak) | **ASSUMPTION** (A6) | Short bullet suggestions attached to the review; no auto-rewrite in v1 |
| Dashboard: pending approvals, approval time, trend content, revision requests | **P1, P2, P3** | **PAIN** | Full depth — this is the manager's anti-bottleneck surface |
| Dashboard: brand score, originality score | P5 (weak) | **ASSUMPTION** (A6) | Simple averages of AI scores; no trends/history charts in v1 |
| Analytics: average approval time, bottlenecks, revision count, publishing speed | **P1, P2** | **PAIN** + A11 | Compute from approval events (free by-product of the event log); simple tables/charts, no custom report builder |
| Analytics: trend success | P3 (weak) | **ASSUMPTION** (A15) | Implemented honestly as "published-before-expiry rate" |
| Activity log | P4 (partial) | **INFRA** | Append-only log, filterable list; no export in v1 |

**Summary:** the validated core of BrandFlow AI is the **approval workflow + centralized comments + trend expiry visibility + manager dashboard**. That is where engineering depth goes. AI Review, priority scoring, and the extended brand profile are handbook-mandated but assumption-heavy; they are built thin, advisory, and optional so that being wrong about them is cheap.

---

## 5. Interview guide

**Who:** 8–12 participants. Mix: 4–5 from marketing agencies (include at least 2 account/creative managers who approve work), 4–5 from in-house digital marketing teams, 1–2 founders who approve their own brand's content. This mix directly tests A12.

**Method:** 30–40 min semi-structured interviews. Ask about **past behavior, not hypotheticals** ("tell me about the last time…", never "would you use…") except in section G, which is explicitly labeled speculative. Record which assumption each answer feeds.

### A. Screener (5 min)

1. What's your role, and what does your team look like? (size, writers vs. approvers) → *A9, A12*
2. Roughly how many content pieces does your team publish per week, and on which channels?
3. Are you the person who approves content, creates it, or both? → *A9*

### B. Current workflow — the anchor story (10 min)

4. Walk me through the **last piece of content** your team published — from idea to live post. Who touched it, in what tools, and how long did each step take? → *A1, A8, baseline for everything*
5. Where in that journey did the piece sit idle the longest? Why? → *A1, A2*
6. How many people had to say "yes" before it went live? Were any of them outside your company (a client)? → **A8 — the most important structural question for agencies**

### C. Approval pain (P1, P2 — A1, A2)

7. How often does a piece wait more than a day for approval? More than three days? → *A1*
8. Tell me about a piece of content that was delayed and it actually cost you something. What was the cost? → *A1*
9. When approvals are slow, what's usually the real reason? (Approver too busy? Didn't know it was waiting? Content needed rework? Brief was unclear?) → **A2 — decides workflow-fix vs. quality-fix**
10. What do you do today when something is stuck? (chase on WhatsApp? escalate? publish anyway?) → *A2, A3*
11. (For approvers) When you sit down to review, how do you decide what to look at first? → *A10*

### D. Feedback fragmentation (P4 — A3, A14)

12. Where does feedback on a draft actually happen today — in the doc, in chat, in meetings? Show me a recent example if you can. → *A3*
13. Has feedback ever been lost or missed because it lived in a chat thread? What happened? → *P4 validation*
14. Your team already uses Slack/WhatsApp all day. What would it take for a review conversation to happen in a separate tool instead? Has your team tried and abandoned a tool like that before? Which one, and why did it die? → **A3 — the adoption question**
15. When something urgent needs your attention, which notification do you actually see within an hour: in-app, email, Slack, WhatsApp? → *A14*

### E. Trend-sensitive content (P3 — A4)

16. Tell me about the last time you made content tied to a trend or moment. Did it ship in time? → *A4*
17. How often does trend content miss its window — monthly, weekly, rarely? What happens to it? (killed? published late anyway?) → *A4*
18. When something is time-critical, how do you flag that to the approver today? Does it work? → *A4, A14*

### F. Brand governance (P5 — A5)

19. Does your brand have written guidelines? In what form (PDF, deck, wiki, someone's head)? When did someone last actually open them? → *A5*
20. Are there words or phrases your brand must never use? How is that enforced today? Has a violation ever shipped? → *A5, A7 — concrete flag value*
21. Who would fill in a structured brand profile (mission, tone, personality, USP…) if a tool asked for it? Would it stay up to date? → *A5*
22. "Teams copy competitors instead of building original brands" — does that resonate with your experience? Is originality something you *actively* measure or worry about? → *P5 confidence*

### G. AI review (A6, A7 — explicitly speculative section, run last)

23. (Approvers) What do you actually check when you review a piece? What makes you send it back? → *baseline for score dimensions — do our six dimensions match their real checklist?*
24. Have you used AI tools in your content process? For what, and what did you stop using? → *A6*
25. Show mock: a draft with six 0–100 scores vs. the same draft with three concrete flags ("uses forbidden word 'cheap'", "no CTA", "reading level too complex"). Which would change what you do next? → **A7**
26. If an AI scored a draft 62/100 on brand consistency, what would you want to know before acting on that? Would you ever approve *because* the score was high without reading it? → *A6, and a guardrail check*

### H. Analytics & reporting (A11)

27. Do you currently measure how long approvals take? Does anyone ask for that number? Who? → *A11*
28. If you could see that one person is the bottleneck on 80% of delayed content, what would you actually do with that information? Has team friction ever stopped you from acting on data like this? → *A11*

### I. Wrap-up

29. Of everything we discussed — slow approvals, scattered feedback, missed trends, brand consistency — which one, if fixed tomorrow, changes your week the most? → *forced ranking of P1–P5*
30. What did I not ask about that frustrates you most in content operations? → *discovery*

### Validation thresholds (decision rules, set before interviewing)

| Assumption | Validated if… | Action if invalidated |
|---|---|---|
| A1 | ≥60% report weekly delays >24h with at least one concrete cost story | Reposition around fragmentation (P4) instead of speed |
| A2 | Availability/visibility named as primary cause by ≥50% of approvers | Shift depth from queues/alerts to briefing + AI pre-review (raises A6's priority) |
| A3 | ≥50% can name feedback lost in chat AND haven't abandoned a similar tool for channel-switch reasons | Promote email notifications into MVP (M6); plan Slack integration immediately post-trial |
| A4 | ≥40% report trend content missing its window at least monthly | Reduce M7 to a due-date field + sort |
| A6/A7 | Concrete flags preferred in Q25 by majority → keep flags primary, gauges secondary | If AI output distrusted outright: keep M8 minimal (rule-based forbidden-word/CTA checks + one LLM call), spend saved effort on M6 polish |
| A8 | If ≥3 of 5 agency participants require client approval | Add "external reviewer" role to backlog as highest post-MVP item; note in requirements as known gap |

---

## 6. How this feeds the specification

- Every functional requirement in `requirements.md` carries a **Basis** tag (P#, A#, or INFRA) matching §4.
- Assumption-based features get MoSCoW priority no higher than **Should**, and their acceptance criteria in `acceptance_criteria.md` describe the thin version only.
- Milestones M7, M8, M10 in `plan.md` each open with a "re-scope checkpoint" referencing the assumptions they depend on.
- Architectural escape hatches (`architecture.md`): AI review is advisory and behind a provider interface; priority score is a pure function replaceable by deadline sort; notifications are an abstraction so email can slot in if A3/A14 fail.
