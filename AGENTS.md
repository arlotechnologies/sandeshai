# AGENTS.md — AI Coding Agent Guide for Sandesh AI (`ai-marketing/`)

This document defines the architecture, conventions, security invariants, and verification workflows for AI coding agents working in this repository.

## 1. Repository Scope
- This git repository contains **only** the Sandesh AI application (`ai-marketing/`).
- Remote `origin`: `https://github.com/arlotechnologies/sandeshai.git` (`main`).
- Never commit `.env*` secrets, SQLite `.db` files, `__pycache__/`, `*.pyc`, or `.claude/`.

## 2. Project Layout
```text
.
├── src/
│   ├── app/
│   │   ├── (app)/              # Authenticated dashboard routes (audiences, broadcasts, pipelines, campaigns, crm, inbox, settings, ...)
│   │   ├── (auth)/             # Arlo Auth UI (sign-in, sign-up, auth/callback, forgot-password)
│   │   └── api/                # Next.js Route Handlers (auth/arlo/session, auth/sync, admin/verify, asli-mail/*)
│   ├── components/             # Shared UI, sidebar, topbar, navbar, animations
│   ├── context/                # ArloAuthContext, ThemeContext, ToastContext, MobileMenuContext
│   ├── lib/
│   │   ├── arlo-auth.ts        # Typed Arlo Auth REST client (https://auth.arlotechnologies.in/docs)
│   │   ├── arlo-server.ts      # Server-side cookie/token verification helper
│   │   ├── auth-helpers.ts     # Client session/workspace helpers
│   │   ├── demo.ts             # Local non-production demo mode bootstrap
│   │   └── api/                # Frontend API client modules (client.ts, emailPlatform.ts, webhooks.ts, templates.ts, ...)
│   └── proxy.ts                # Next.js 16 route protection middleware
├── backend/
│   ├── app/
│   │   ├── api/v1/             # FastAPI routers (auth, transactional, audiences, broadcasts, pipelines, domains, webhooks, ...)
│   │   ├── middleware/         # tenant.py (Arlo + JWT auth), api_key_auth.py, dual_auth.py, rbac.py, security_headers.py
│   │   ├── models/models.py    # SQLAlchemy 2.0 ORM models (PostgreSQL + SQLite dev/test compatibility)
│   │   ├── services/           # arlo_auth_service.py, pipeline_runner.py, bulk_sender.py, send_providers.py, scheduler.py, broadcast_service.py, mail_sync_service.py, ...
│   │   ├── utils/              # jwt.py, password.py, security.py (Fernet), tracking.py, unsubscribe.py, rate_limit.py
│   │   ├── config.py           # Pydantic settings + production secret validation
│   │   ├── database.py         # Async SQLAlchemy engine, URL normalization & forward-only sync_schema()
│   │   ├── main.py             # FastAPI entrypoint, lifespan schema sync, inline worker loop
│   │   └── worker.py           # Celery Beat & worker tasks sharing pipeline_runner
│   ├── seed_demo.py            # Idempotent demo data seeder
│   └── tests/                  # unittest IsolatedAsyncioTestCase suites
├── docs/                       # Operational, deployment, and audit documentation
├── render.yaml                 # Render Blueprint (API + Celery worker + Valkey + Postgres)
├── apprunner.yaml              # AWS App Runner config (pair with RDS PostgreSQL + Amazon SES)
├── vercel.json                 # Vercel frontend config
├── IMPLEMENTATION_STACK.md     # Complete stack & API specification
└── CLAUDE.md                   # Claude Code quick rules
```

## 3. Non-Negotiable Architecture & Security Invariants

1. **Tenant Isolation Everywhere**:
   - Every workspace-scoped route **must** verify access via `verify_workspace_access`, `verify_tenant_access`, `require_scope`, or `resolve_principal` (`backend/app/middleware/dual_auth.py`).
   - Never trust `organization_id` or `workspace_id` from request payloads or query strings without checking membership.
   - `X-User-Email` fallback in `tenant.py` is strictly gated to `settings.debug == True` and only when **no** `Authorization` header is present.

2. **Authentication (Arlo Auth + Local JWT)**:
   - Follow `https://auth.arlotechnologies.in/docs` exactly: `@arlo-auth/js` is not published to npm; use `src/lib/arlo-auth.ts` REST calls with `NEXT_PUBLIC_ARLO_CLIENT_ID` (`arlo_pub_...`).
   - Keep `ARLO_SECRET_KEY` (`arlo_sk_...`) strictly server-side (`backend/app/config.py`). Never expose it in `GET /api/v1/auth/config` or any `NEXT_PUBLIC_*` variable.
   - Arlo Auth passwords require **12–128 characters**; OAuth uses **S256 PKCE** + `state` verification.
   - Backend `ArloAuthService` verifies RS256 `at+jwt` tokens via cached JWKS (5-min TTL, single forced refresh on unknown `kid`) and falls back to Server API (`/api/v1/server/tokens/verify`) or `/api/v1/auth/me` for HS512 or revocation checks.

3. **Database Schema Compatibility (Neon PostgreSQL + SQLite)**:
   - `backend/app/database.py:sync_schema()` runs `create_all()` plus forward-only **nullable** column additions.
   - **Never** add NOT NULL columns without explicit migrations, and **never** mutate existing PostgreSQL `Enum` values (e.g., `EmailStatus`) in place. Cancelled emails keep `EmailStatus.FAILED` with `cancelled_at` and `failure_code="CANCELLED"`, presenting `"CANCELLED"` in API responses.
   - Use `_normalize_async_database_url()` semantics so `postgres://`, `postgresql://`, and `?sslmode=require&channel_binding=require` URLs work seamlessly with `asyncpg`.

4. **Email Engine & Pipeline Integrity**:
   - The `emails` table is the durable send queue — never put unsent mail solely in memory or Redis.
   - Both Celery Beat (`worker.py`) and the inline fallback (`bulk_sender.inline_worker_loop`) must call `app.services.pipeline_runner` so telemetry, locks, and cadences remain unified.
   - Wrap blocking network/CPU work (`IMAPService.fetch_messages`, RSA keygen, DNS lookups, SMTP sends) in `asyncio.to_thread`.
   - Always sanitize custom email headers (block CRLF and reserved headers) and validate outgoing webhook URLs via `WebhookService.is_safe_webhook_url()` (SSRF protection).

5. **Frontend Standards**:
   - Use `apiRequest()` from `src/lib/api/client.ts` and `resolveActiveWorkspaceId()` from `src/lib/auth-helpers.ts`.
   - Wrap components calling `useSearchParams()` in `<Suspense>` for Next.js 16 static prerendering.
   - Match existing dark/light theme tokens (`bg-background-5`, `bg-background-6`, `border-stroke-1/10`, `text-opai-purple`, `text-opai-cyan`, `text-opai-green`, `font-instrument-serif`, `font-ibm-plex-mono`, `font-inter-tight`).
   - Do not add mock fallback data on real API error paths; display explicit inline errors or toasts.

## 4. Exact Model Field Gotchas
- `User` uses `name` (not `full_name`) and `hashed_password` (nullable for Arlo Auth users).
- `OrganizationMember.role` uses `MemberRole` enum (`MemberRole.OWNER`, `ADMIN`, `MEMBER`).
- `create_access_token(subject: str, claims: dict)` lives in `app.utils.jwt` (not `app.utils.security`).
- `domain_service.generate_dkim_keypair()` returns `{"private_pem": str, "public_b64": str}` (dict, not tuple).
- `AuditLog` uses `details` JSON column.

## 5. Verification Commands
On Windows PowerShell 5.1, use `;` (not `&&`/`||`). Quote paths containing `(app)` or `(auth)` in git commands.

```powershell
# Backend tests (no live Groq required)
Set-Location backend
$env:GROQ_API_KEY = ""; $env:ENV_NAME = "test"; $env:DEBUG = "false"
python -m unittest tests.test_arlo_auth tests.test_engine_pipelines tests.test_resend_features tests.test_transactional tests.test_email_events tests.test_tenant_isolation -v

# Backend import + typing.get_type_hints() check
python -c "import app.main, typing, inspect, pkgutil, importlib, app.services, app.api.v1, app.middleware; [typing.get_type_hints(o) for pkg in (app.services, app.api.v1, app.middleware) for _, m, _ in pkgutil.iter_modules(pkg.__path__, pkg.__name__ + '.') for _, o in inspect.getmembers(importlib.import_module(m), inspect.isfunction) if o.__module__ == m]; print('IMPORT_AND_TYPEHINTS_OK')"

# Frontend checks
Set-Location ..
npx tsc --noEmit
npm run build
```

> Note: `uvicorn` started without `--reload` requires restarting the server after backend edits. `test_groq_provider.py` requires a valid live `GROQ_API_KEY`. `test_bulk_sender.py` includes a 50k-row SQLite stress test that can take several minutes on local disk.

## 6. Git Push Rules
- Always verify `git diff --cached --stat` before committing.
- Never stage `.env*`, `backend/nexsas_dev.db`, `__pycache__/`, `*.pyc`, or `.claude/`.
- On multi-account Windows Credential Manager machines:
  `git -c credential.https://github.com.username=arlotechnologies push origin main`
