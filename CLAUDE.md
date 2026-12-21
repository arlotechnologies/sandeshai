# CLAUDE.md — Claude Code Guide for Sandesh AI

Read **[AGENTS.md](./AGENTS.md)** and **[IMPLEMENTATION_STACK.md](./IMPLEMENTATION_STACK.md)** for full architecture, API contracts, and security invariants.

## Stack Snapshot
- **Frontend**: Next.js 16.1.6 (App Router, Turbopack), React 19.2.3, TypeScript 5, Tailwind CSS v4.
- **Backend**: FastAPI (async), SQLAlchemy 2.0 (`asyncpg` / `aiosqlite`), Pydantic v2, Celery + Valkey/Redis, Gunicorn/Uvicorn.
- **Database**: PostgreSQL (Neon / Render / Amazon RDS); SQLite for isolated unit tests.
- **Auth**: **Arlo Auth** (`https://auth.arlotechnologies.in/docs`) REST + PKCE OAuth + TOTP 2FA + RS256 JWKS verification, plus local HS256 JWT compatibility (`AUTH_PROVIDER=both|arlo|local`).
- **Email Engine**: Durable `emails` queue, 7 unified pipelines (`pipeline_runner.py`), Resend-compatible API (`/api/v1/emails`, `/batch`, `/audiences`, `/broadcasts`, `/webhooks/*/deliveries`), SMTP relay / direct-to-MX, 2048-bit DKIM signing & rotation, RFC 8058 one-click unsubscribe.
- **AI**: Groq Cloud API with deterministic heuristic/template fallbacks.

## Shell & Git Conventions
- On Windows PowerShell 5.1, chain commands with `;` (never `&&` or `||`), and quote paths containing `(app)` or `(auth)` (e.g. `'src/app/(app)/pipelines/page.tsx'`).
- Never read, print, commit, or push `.env*`, API keys, `backend/nexsas_dev.db`, `__pycache__/`, `*.pyc`, or `.claude/`.
- Push to `origin main` (`https://github.com/arlotechnologies/sandeshai.git`).

## Essential Rules Before Editing
1. **Do not mutate PostgreSQL enums** (e.g. `EmailStatus`). Only add nullable columns via ORM so `sync_schema()` applies them cleanly on Neon/RDS/SQLite.
2. **Enforce tenant isolation** on every endpoint (`verify_workspace_access`, `require_scope`, or `dual_auth.resolve_principal`).
3. **Keep `ARLO_SECRET_KEY` server-only**; only `NEXT_PUBLIC_ARLO_API_URL` and `NEXT_PUBLIC_ARLO_CLIENT_ID` belong in browser bundles.
4. **Route background jobs through `pipeline_runner.py`** so inline fallback and Celery Beat stay identical.
5. **Wrap `useSearchParams()` in `<Suspense>`** in App Router pages so `npm run build` succeeds cleanly.
6. **Verify before reporting done**: run relevant `python -m unittest`, `typing.get_type_hints()` check, `npx tsc --noEmit`, and `npm run build`.

## Frequently Used Commands
```bash
# Start backend (FastAPI)
cd backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Start frontend (Next.js)
npm run dev

# Run core backend verification suites
cd backend
GROQ_API_KEY="" ENV_NAME=test DEBUG=false python -m unittest tests.test_arlo_auth tests.test_engine_pipelines tests.test_resend_features tests.test_transactional tests.test_email_events tests.test_tenant_isolation -v

# Typecheck & production build
npx tsc --noEmit
npm run build
```

## Key Entrypoints
- Frontend auth client/context: `src/lib/arlo-auth.ts`, `src/lib/arlo-server.ts`, `src/context/ArloAuthContext.tsx`, `src/proxy.ts`
- Backend auth verification: `backend/app/services/arlo_auth_service.py`, `backend/app/middleware/tenant.py`, `backend/app/api/v1/auth.py`
- Engine pipelines: `backend/app/services/pipeline_runner.py`, `backend/app/api/v1/pipelines.py`, `backend/app/worker.py`
- Email platform: `backend/app/api/v1/transactional.py`, `audiences.py`, `broadcasts.py`, `domains.py`, `webhooks.py`, `backend/app/services/bulk_sender.py`, `send_providers.py`, `broadcast_service.py`
