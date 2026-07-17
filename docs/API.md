# BrandFlow AI — API Reference

Base URL: `/api/v1` (in the browser, requests go same-origin and are proxied
to the FastAPI service by the Next.js rewrite — ADR-9). The full machine-
readable spec is [`openapi.json`](openapi.json); an interactive Swagger UI is
served at `/docs` in non-production environments.

## Conventions

- **Auth:** send `Authorization: Bearer <access_token>`. The 15-minute access
  token is returned by signup/login/refresh and held in memory by the client;
  the rotating refresh token lives in an httpOnly `brandflow_refresh` cookie
  and is exchanged at `POST /auth/refresh`. See [Auth model](#auth-model).
- **Brand scoping:** brand-scoped routes take the brand id in the **path**.
  Non-members receive `404` (existence hiding); members lacking the required
  role receive `403` (SEC-5).
- **Errors:** every error uses one envelope —
  `{"error": {"code": "...", "message": "...", "details": ...}}`. Common codes:
  `validation_error` (422), `unauthorized` (401), `forbidden` (403),
  `not_found` (404), `conflict` (409), `rate_limited` (429).
- **Roles:** `creator` < `manager` < `admin` (per brand). Full matrix in
  [requirements.md §3.9](../requirements.md).

## Auth model

```
signup / login ──▶ { access_token, user }  + Set-Cookie: brandflow_refresh (httpOnly)
     │
     ├─ access token (≤15 min, in memory)  ─▶ Authorization: Bearer …
     └─ on 401, POST /auth/refresh (cookie) ─▶ new access token + rotated cookie
                                               (reuse of a rotated token revokes the family)
logout ──▶ revokes the refresh-token family
```

## Endpoints

### Auth — `/auth`
| Method | Path | Purpose | Auth |
|---|---|---|---|
| POST | `/auth/signup` | Create account, return session | — (rate-limited) |
| POST | `/auth/login` | Log in, return session | — (rate-limited) |
| POST | `/auth/refresh` | Rotate refresh cookie, new access token | refresh cookie |
| POST | `/auth/logout` | Revoke the refresh-token family | refresh cookie |
| POST | `/auth/forgot-password` | Email a reset link (uniform response) | — (rate-limited) |
| POST | `/auth/reset-password` | Set a new password from a token | — (rate-limited) |
| GET | `/auth/me` | Current user | Bearer |

### Brands & members — `/brands`
| Method | Path | Purpose | Min role |
|---|---|---|---|
| POST | `/brands` | Create a brand (creator becomes admin) | any user |
| GET | `/brands` | Brands the user belongs to (switcher) | any user |
| GET | `/brands/{brand_id}` | Brand profile + your role + completeness | creator |
| PATCH | `/brands/{brand_id}` | Update brand profile | manager |
| GET | `/brands/{brand_id}/members` | List members | creator |
| POST | `/brands/{brand_id}/members` | Invite by email / attach existing user | admin |
| PATCH | `/brands/{brand_id}/members/{user_id}` | Change role | admin |
| DELETE | `/brands/{brand_id}/members/{user_id}` | Remove member | admin |
| GET | `/brands/{brand_id}/invitations` | Pending invitations | admin |
| DELETE | `/brands/{brand_id}/invitations/{invitation_id}` | Revoke invitation | admin |

### Content — `/brands/{brand_id}/content` and `/content`
| Method | Path | Purpose | Min role |
|---|---|---|---|
| POST | `/brands/{brand_id}/content` | Create content (Draft) | creator |
| GET | `/brands/{brand_id}/content` | List (filter/sort/paginate; `?status`, `?type`, `?assigned_to_me`, `?sort`, `?include_expired`, `?limit`, `?offset`) | creator |
| GET | `/brands/{brand_id}/content/escalations` | Escalating trend content | creator |
| GET | `/content/{content_id}` | Content detail + `available_transitions` | member |
| PATCH | `/content/{content_id}` | Edit (Draft / Revision only) | author or manager |
| DELETE | `/content/{content_id}` | Soft delete | author (draft) / admin |
| PUT | `/content/{content_id}/assignees` | Set assignees | author or manager |
| POST | `/content/{content_id}/attachments` | Upload media (≤10 MB image) | author or manager |
| DELETE | `/content/{content_id}/attachments/{attachment_id}` | Remove media | author or manager |
| GET | `/media/{attachment_id}?exp&sig` | Stream a file via a signed URL | signed token |

### Workflow — `/content/{content_id}`
| Method | Path | Purpose |
|---|---|---|
| POST | `/content/{content_id}/transitions` | The single status-change endpoint (`{to_status, note?, scheduled_for?}`) |
| GET | `/content/{content_id}/events` | Approval history timeline |
| GET | `/content/{content_id}/versions` | Version snapshots |
| GET | `/content/{content_id}/versions/{version_id}` | One version (read-only) |
| GET | `/content/{content_id}/comments` | Comment thread |
| POST | `/content/{content_id}/comments` | Add a comment |

### AI review — `/content/{content_id}`
| Method | Path | Purpose |
|---|---|---|
| GET | `/content/{content_id}/ai-review` | Advisory review for the latest version |
| GET | `/content/{content_id}/versions/{version_id}/ai-review` | Review for a specific version |
| POST | `/content/{content_id}/ai-review/retry` | Re-run the review (rate-limited) |

The review is **advisory** — scores never gate approval, and deterministic
findings (forbidden words, missing CTA, readability) persist even if the LLM
provider is unavailable (FR-AI-2/3).

### Dashboard / analytics / activity — `/brands/{brand_id}`
| Method | Path | Purpose | Min role |
|---|---|---|---|
| GET | `/brands/{brand_id}/dashboard` | Role-aware dashboard payload | creator |
| GET | `/brands/{brand_id}/analytics?period=7\|30\|90` | Approval time, bottlenecks, revisions, publishing speed, trend on-time rate | creator |
| GET | `/brands/{brand_id}/activity?action&actor_id&cursor&limit` | Activity log (cursor-paginated) | manager |

## Example: log in and read the dashboard

```bash
# 1. Log in (stores the refresh cookie in cookies.txt, prints the access token)
TOKEN=$(curl -s -c cookies.txt -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"manager@brandflow.demo","password":"demo-pass-123"}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2. Find a brand id
BRAND=$(curl -s http://localhost:8000/api/v1/brands -H "Authorization: Bearer $TOKEN" \
  | python -c "import sys,json;print(json.load(sys.stdin)[0]['id'])")

# 3. Read the dashboard
curl -s http://localhost:8000/api/v1/brands/$BRAND/dashboard -H "Authorization: Bearer $TOKEN"
```
