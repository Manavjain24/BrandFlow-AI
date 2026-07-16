# BrandFlow AI — Security Audit (M12 exit gate)

Maps every security requirement (`requirements.md` §5, SEC-1…8) to its
implementation, plus the deployment hardening added in M12. Audited
2026-07-14 against commit on `main`.

## SEC-1…8 checklist

| # | Requirement | Status | Where |
|---|---|---|---|
| SEC-1 | Passwords hashed with bcrypt; never logged or returned | ✅ | `core/security.py` (`hash_password`/`verify_password`, bcrypt); `UserResponse` omits the hash |
| SEC-2 | Short-lived JWT (≤15 min); rotating refresh token, stored **hashed**, httpOnly + Secure + SameSite=strict cookie, revocable | ✅ | `core/security.py` (HS256, 15-min exp); `services/auth_service.py` (rotation + reuse-detection revokes the family); `api/v1/auth.py` (`_set_auth_cookies`: httponly, `secure=is_production`, samesite=strict, scoped path) |
| SEC-3 | Rate limiting on auth + AI trigger | ✅ | `core/rate_limit.py` (slowapi); login 10/min, signup 5/min, forgot 5/15min, AI retry 10/min |
| SEC-4 | Input validated at both edges; server authoritative | ✅ | Pydantic v2 schemas server-side; Zod mirrors client-side; server always re-validates |
| SEC-5 | Every brand-scoped endpoint verifies membership + role server-side; brand id from path, never body | ✅ | `api/deps.py` (`require_brand_role`, `get_content_context`); non-members get 404, wrong-role 403 — covered by `test_brands.py`, `test_content.py`, `test_dashboard.py`, `test_analytics.py` tenancy tests |
| SEC-6 | ORM / parameterized queries only; no string-built SQL | ✅ | SQLAlchemy 2.0 throughout; no raw SQL in `app/` |
| SEC-7 | Secrets via env vars; `.env.example` documented; never committed; prod refuses the dev secret | ✅ | `core/settings.py` (pydantic-settings + `validate_production_secrets`); `.env`/`media`/`*.db` gitignored; `render.yaml` uses `sync:false` / `generateValue` |
| SEC-8 | Media validated by MIME + size; served via signed URLs, not the API process trusting the client | ✅ | `services/storage.py` (MIME allowlist, 10 MB cap, HMAC-signed time-limited URLs); `services/content_service.py` `add_attachment` |

## M12 hardening added

- **Security headers** on both apps (verified via curl in production mode):
  - API (`app/main.py` `SecurityHeadersMiddleware`): `X-Content-Type-Options: nosniff`,
    `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`,
    `Cross-Origin-Opener-Policy: same-origin`, `Permissions-Policy`, plus
    `Strict-Transport-Security` in production only.
  - Web (`next.config.ts` `headers()`): the same set with a browser-appropriate
    `Referrer-Policy: strict-origin-when-cross-origin`.
- **CORS** locked to the configured Vercel origin — verified the allowed origin
  is echoed and a foreign origin gets no `Access-Control-Allow-Origin`.
- **Docs disabled in production** — `/docs` returns 404 when `ENVIRONMENT=production`.
- **Migrations run before serving** — `render.yaml` `preDeployCommand: alembic upgrade head`.
- **HTTPS everywhere** — Render and Vercel terminate TLS; HSTS asserts it.

## Verified locally (production mode)

```
ENVIRONMENT=production JWT_SECRET=<strong> uvicorn app.main:app
→ /health 200 with all 6 headers incl. HSTS
→ /docs 404
→ boot with the dev JWT secret → RuntimeError (refuses to start)
→ CORS: allowed origin echoed; evil origin rejected
```

## Known issues / follow-ups

- **`api/requirements-dev.txt` pins `httpx2>=0.1`** (a stale, unrelated 2020
  package), not `httpx`. FastAPI's `TestClient` imports `httpx`, so a clean
  `pip install -r requirements-dev.txt` in CI would install the wrong package
  and the test job would fail at import. **Production is unaffected** —
  `requirements.txt` pulls `httpx` transitively via FastAPI, so the deployed
  API and `render.yaml` build are fine. Fix is one line (`httpx2>=0.1` →
  `httpx>=0.28`); left untouched pending owner confirmation.
- **Media storage is local disk** (`services/storage.py` `LocalDiskStorage`).
  Behind the `StoragePort` interface a Supabase Storage adapter is the
  intended production backend; on Render's ephemeral disk uploads do not
  survive a redeploy until that adapter lands. Signed-URL semantics already
  match Supabase, so it is an adapter swap, not a redesign.
- **AI review runs synchronously** on submit. Fine with the mock; with the
  real Claude provider, move it to a background task/queue so submit latency
  stays low (the provider interface makes this localized).
