# Sandesh AI

**Turn outreach into opportunity.** Multi-tenant AI sales outreach, CRM, autonomous reply agent, and Resend-compatible transactional & broadcast email platform — powered by **Next.js 16 (Turbopack)**, **FastAPI**, **PostgreSQL (Neon / RDS / Render)**, **Arlo Auth**, **Groq AI**, and **Celery / Valkey**.

![Next.js](https://img.shields.io/badge/Next.js-16.1.6-black)
![React](https://img.shields.io/badge/React-19.2.3-149eca)
![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178c6)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon%20%2F%20RDS-336791)
![Arlo Auth](https://img.shields.io/badge/Auth-Arlo%20Auth-4f46e5)

---

## Architecture

```text
Browser / API Client
  ├── Next.js 16 App Router (Turbopack, Port 3000)
  │     ├── Arlo Auth REST + HttpOnly Cookie Session Bridge (/api/auth/arlo/session)
  │     ├── Protected Route Proxy Middleware (src/proxy.ts)
  │     └── API Rewrite Proxy (/api/v1/* -> BACKEND_URL/api/v1/*)
  │
  └── FastAPI Async Backend (Port 8000)
        ├── Auth Layer: Arlo Auth (RS256 JWKS / Server API / /me) + Local HS256 JWT
        ├── Tenant Isolation: Organization → Workspace → Role-Checked RBAC
        ├── Unified Engine Pipelines (7 coordinated jobs, shared by Celery Beat & inline worker)
        ├── Email Delivery Engine: SMTP Relay / Direct-to-MX, DKIM 2048-bit, Warm-up, VERP
        ├── PostgreSQL (SQLAlchemy Async + asyncpg; Neon / Render / Amazon RDS)
        ├── Valkey / Redis (Celery broker + distributed API rate limiting)
        ├── Groq Cloud AI (with deterministic heuristic fallbacks)
        └── n8n Workflow Proxy + MinIO S3-compatible backups (optional)
```

---

## Key Capabilities

| Area | Highlights |
| --- | --- |
| **Authentication (Arlo Auth)** | Email/password signup + email verification code, Google & GitHub OAuth (S256 PKCE), TOTP 2FA + recovery codes, active device/session management, password reset, RS256 JWKS verification, optional Server API live revocation checks (`https://auth.arlotechnologies.in/docs`). |
| **Resend-Compatible Email API** | `POST /api/v1/emails` (`cc`, `bcc`, custom `headers`, `tags`, base64 & inline `content_id` `attachments`, `template_id` + `variables`, future `scheduled_at`, `Idempotency-Key`), `POST /api/v1/emails/batch` (up to 100), `GET /api/v1/emails`, `PATCH /api/v1/emails/{id}`, `POST /api/v1/emails/{id}/cancel`, `POST /api/v1/emails/{id}/resend`, `GET /api/v1/emails/{id}/events`. |
| **Audiences & Broadcasts** | Dual-auth (`X-API-Key` or JWT) Audiences & Contacts CRUD, bulk upsert (up to 5,000), unsubscribe management, Broadcasts composer/scheduler/sender with live open/click/bounce stats, suppression enforcement, and RFC 8058 one-click unsubscribe. |
| **Sender Domains & Deliverability** | SPF/DKIM/DMARC DNS verification, 2048-bit RSA DKIM signing & key rotation (`POST /domains/{id}/rotate-dkim`), warm-up daily caps, relay or direct-to-MX transport, bounce/complaint parsing (Svix/Resend webhooks & IMAP DSN). |
| **Unified Engine Pipelines** | Single orchestrator (`backend/app/services/pipeline_runner.py`) running 7 pipelines across Celery Beat and single-process inline fallback, with durable `pipeline_runs` history, `/pipelines` monitor UI, and manual tick triggers. |
| **CRM, Campaigns & AI Agent** | Leads, Companies, Deals Kanban, Smart Lists, CSV import, Multi-step Sequences with sending windows/timezones/daily limits, A/B experiments (MD5 deterministic assignment + Z-test), Unified Inbox (Gmail/Outlook OAuth + IMAP), AI Reply Agent (approval & auto modes), AI Copilot, Automations & n8n proxy. |
| **Webhooks, API Keys & Billing** | HMAC-SHA256 outgoing webhooks with SSRF protection, delivery logs, and one-click replay; SHA-256 hashed scoped API keys; RBAC team invitations; Free/Starter/Pro/Business plans (mock/Stripe) with entitlements; Platform Admin health center. |

---

## Quick Start (Local Development)

### Prerequisites
- Node.js 20+
- Python 3.11+ (3.12 recommended)
- PostgreSQL database (e.g., [Neon](https://neon.tech)) or local SQLite for quick dev/tests
- Optional: Valkey/Redis, Mailpit (`localhost:1025`), Groq API key, Arlo Auth project (`arlo_pub_...`)

### 1. Backend (FastAPI)

```bash
cd backend
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt

# Seed sample demo workspace (optional)
python seed_demo.py

# Start API server (automatically runs sync_schema() on startup)
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

API docs: `http://127.0.0.1:8000/docs` | Readiness probe: `http://127.0.0.1:8000/api/v1/health/ready`

### 2. Frontend (Next.js 16)

```bash
npm install
npm run dev
```

App URL: `http://localhost:3000`

### 3. Background Worker (Production / Celery Mode)

When `VALKEY_URL` is unreachable and `BULK_INLINE_WORKER=true`, the API runs all 7 pipelines inline automatically. In production with Valkey/Redis:

```bash
cd backend
celery -A app.worker worker --beat --loglevel=info --concurrency=2
```

---

## Environment Variables

Copy `.env.example` → `.env.local` (frontend) and configure `backend/.env`. Never commit real secrets.

### Frontend (Vercel)
| Variable | Purpose |
| --- | --- |
| `BACKEND_URL` | Internal/public FastAPI base URL used by `next.config.ts` rewrites and Route Handlers |
| `NEXT_PUBLIC_API_URL` | Client API base (e.g. `https://api.example.com/api/v1` or `/api/v1`) |
| `NEXT_PUBLIC_ARLO_API_URL` | Arlo Auth base URL (`https://auth.arlotechnologies.in`) |
| `NEXT_PUBLIC_ARLO_CLIENT_ID` | Arlo Auth public environment client ID (`arlo_pub_...`) |
| `PLATFORM_ADMIN_EMAILS` | Comma-separated emails permitted on `/api/admin/verify` (fail-closed if empty) |
| `NEXT_PUBLIC_DEMO_MODE` | Local non-production demo mode only (`false` in production) |

### Backend (Render / AWS App Runner)
| Variable | Purpose |
| --- | --- |
| `ENV_NAME` / `DEBUG` | `production` / `false` (startup fails if unsafe defaults are used in production) |
| `DATABASE_URL` | Async Postgres URL (`postgres://`, `postgresql://`, or `postgresql+asyncpg://` — auto-normalized) |
| `AUTH_PROVIDER` | `both` (default), `arlo`, or `local` |
| `AUTH_SECRET` | Strong random secret for local JWT signing |
| `ARLO_API_URL` / `ARLO_CLIENT_ID` | Arlo Auth API host & public environment client ID |
| `ARLO_SECRET_KEY` | Optional server-only `arlo_sk_...` key for live session revocation checks |
| `ENCRYPTION_KEY` | Fernet key for encrypted mailbox credentials & webhook/DKIM secrets |
| `BULK_SMTP_HOST`, `_PORT`, `_USERNAME`, `_PASSWORD`, `_ENCRYPTION` | Shared SMTP relay (Amazon SES, Resend, Postmark, etc.) |
| `VALKEY_URL` / `RATE_LIMIT_REDIS_URL` | Optional Redis/Valkey broker and distributed rate-limit store |
| `GROQ_API_KEY` / `GROQ_MODEL` | Groq inference configuration (falls back to heuristics when unset/unavailable) |
| `N8N_URL` / `N8N_WEBHOOK_SECRET` | Optional n8n workflow proxy settings |

---

## Testing & Verification

```bash
# Backend targeted suites (PowerShell / Bash compatible pattern)
cd backend
GROQ_API_KEY="" ENV_NAME=test DEBUG=false python -m unittest \
  tests.test_arlo_auth \
  tests.test_engine_pipelines \
  tests.test_resend_features \
  tests.test_transactional \
  tests.test_email_events \
  tests.test_tenant_isolation -v

# Backend import & typing.get_type_hints() check
python -c "import app.main, typing, inspect, pkgutil, importlib, app.services, app.api.v1, app.middleware; [typing.get_type_hints(o) for pkg in (app.services, app.api.v1, app.middleware) for _, m, _ in pkgutil.iter_modules(pkg.__path__, pkg.__name__ + '.') for _, o in inspect.getmembers(importlib.import_module(m), inspect.isfunction) if o.__module__ == m]; print('OK')"

# Frontend typecheck & production build
cd ..
npx tsc --noEmit
npm run build
```

---

## Key Frontend Routes

- **Auth**: `/sign-in`, `/sign-up`, `/auth/callback`, `/forgot-password`
- **Core App**: `/dashboard`, `/copilot`, `/leads`, `/leads/import`, `/companies`, `/campaigns`, `/sequences`, `/inbox`, `/crm`
- **Email Platform**: `/domains`, `/audiences`, `/broadcasts`, `/email-logs`, `/pipelines`, `/templates`, `/developers`, `/agent`, `/experiments`
- **Settings & Admin**: `/settings`, `/settings/api`, `/settings/webhooks`, `/settings/security`, `/settings/members`, `/settings/billing`, `/settings/data`, `/settings/audit-log`, `/platform-admin`

---

## Documentation Index

- **[AGENTS.md](./AGENTS.md)** — AI coding agent architecture guide, invariants & workflows
- **[CLAUDE.md](./CLAUDE.md)** — Claude Code quick-reference rules & commands
- **[IMPLEMENTATION_STACK.md](./IMPLEMENTATION_STACK.md)** — Full technical stack, pipelines, API matrix & Arlo Auth architecture
- **[docs/DEPLOY_VERCEL_RENDER_AWS.md](./docs/DEPLOY_VERCEL_RENDER_AWS.md)** — Deployment guide for Vercel, Render, and AWS App Runner / RDS / SES
- **[docs/OPERATIONS.md](./docs/OPERATIONS.md)** — Production operator runbook
- **[docs/OWN_SENDING_ENGINE.md](./docs/OWN_SENDING_ENGINE.md)** — Direct-to-MX sending engine guide
- **[docs/LAUNCH_CHECKLIST.md](./docs/LAUNCH_CHECKLIST.md)** — Pre-flight production checklist

# sandeshai
