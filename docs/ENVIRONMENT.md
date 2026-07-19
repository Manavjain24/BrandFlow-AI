# BrandFlow AI — Environment Guide

Every variable, where it is set, and its default. Templates:
[`api/.env.example`](../api/.env.example), [`web/.env.example`](../web/.env.example).
Secrets are only ever supplied via environment (SEC-7); `.env*` files and the
local SQLite `*.db` are git-ignored.

## API (`api/.env` locally · Render dashboard in prod)

| Variable | Required | Default | Notes |
|---|---|---|---|
| `ENVIRONMENT` | no | `development` | `production` disables `/docs`, enables HSTS, and enforces the JWT-secret check below |
| `DATABASE_URL` | prod | `sqlite:///./dev.db` | Local dev uses SQLite (zero setup). Prod: Supabase **pooled** URI `postgresql+psycopg://…:6543/postgres` |
| `JWT_SECRET` | **prod** | dev sentinel | Signing key (SEC-2). In production the app **refuses to boot** with the dev default. Generate: `python -c "import secrets;print(secrets.token_urlsafe(64))"` |
| `CORS_ORIGINS` | no | `http://localhost:3000` | Comma-separated allowed browser origins. Prod: the Vercel URL |
| `FRONTEND_URL` | no | `http://localhost:3000` | Base URL used to build password-reset links |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | `15` | Access-token lifetime |
| `REFRESH_TOKEN_EXPIRE_DAYS` | no | `14` | Refresh-token lifetime |
| `PASSWORD_RESET_EXPIRE_MINUTES` | no | `30` | Reset-token lifetime |
| `RATE_LIMIT_ENABLED` | no | `true` | SEC-3; disabled only inside tests |
| `AI_PROVIDER` | no | `heuristic` | `heuristic` (deterministic, no key) or `claude` (Anthropic API) |
| `ANTHROPIC_API_KEY` | if `claude` | — | Required only when `AI_PROVIDER=claude` |
| `MEDIA_ROOT` | no | `./media` | Local media directory (dev) |

## Web (`web/.env.local` locally · Vercel dashboard in prod)

| Variable | Required | Default | Notes |
|---|---|---|---|
| `API_URL` | yes | `http://localhost:8000` | **Server-side only** base URL of the API. Used by the Next.js rewrite in `next.config.ts`; never exposed to the browser. Locally this repo defaults to `http://localhost:8001` in `.env.local` (port 8000 may be taken). Prod: the Render URL |

There are no `NEXT_PUBLIC_*` variables — because the browser only ever talks
to the web origin (ADR-9), no API host is shipped to the client.

## Why no client-visible API URL?

The refresh token is an httpOnly cookie. If the browser called the Render API
directly (a different site from Vercel), that cookie would be cross-site —
blocked by `SameSite=Strict` and by Safari's third-party-cookie policy.
Routing every `/api/v1/*` request through the Next.js server (which proxies to
`API_URL`) keeps the cookie first-party and removes CORS from the browser path
entirely. `API_URL` therefore lives only on the server.
