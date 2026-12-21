# Sandesh AI — Implementation Stack & Architecture Specification

Complete technical reference for the Sandesh AI codebase (`ai-marketing/`).

---

## 1. System Architecture Diagram

```mermaid
flowchart TB
  subgraph Client["Client & External Integrations"]
    Browser["Browser (Next.js 16 UI)"]
    ExtAPI["External Apps (X-API-Key)"]
    MailProviders["Gmail / Outlook / IMAP / Resend Webhooks"]
  end

  subgraph Frontend["Frontend — Next.js 16.1.6 (Vercel)"]
    Proxy["Route Proxy Middleware (src/proxy.ts)"]
    AuthBridge["Arlo Auth Cookie Bridge (/api/auth/arlo/session)"]
    Pages["101 App Router Pages (CRM, Email, Pipelines, Auth)"]
    APIRewrite["/api/v1/* Rewrite -> BACKEND_URL"]
  end

  subgraph AuthSvc["Identity Provider"]
    Arlo["Arlo Auth (auth.arlotechnologies.in)\nREST + PKCE OAuth + TOTP 2FA + RS256 JWKS"]
  end

  subgraph Backend["Backend — FastAPI Async (Render / AWS App Runner)"]
    TenantMW["Tenant & Auth Middleware\n(Arlo RS256/Server API/me + Local HS256)"]
    Routers["API v1 Routers\n(Emails, Audiences, Broadcasts, Pipelines, CRM, AI, Billing)"]
    Orchestrator["Unified Pipeline Orchestrator\n(pipeline_runner.py — 7 pipelines)"]
    Sender["Bulk & Transactional Sender\n(SMTP Relay / Direct-to-MX / 2048-bit DKIM)"]
  end

  subgraph Infra["Data & Services"]
    PG["PostgreSQL (Neon / Render / Amazon RDS)"]
    Valkey["Valkey / Redis (Celery Broker & Rate Limits)"]
    Groq["Groq Cloud AI (Heuristic Fallback)"]
    SMTP["SMTP Relay (Amazon SES / Resend / Mailpit)"]
    N8N["n8n Workflow Proxy (Optional)"]
  end

  Browser --> Proxy --> Pages
  Browser --> AuthBridge --> Arlo
  Pages --> APIRewrite --> TenantMW
  ExtAPI --> TenantMW
  MailProviders --> Routers
  TenantMW --> Arlo
  TenantMW --> Routers --> PG
  Routers --> Groq
  Routers --> N8N
  Orchestrator --> Sender --> SMTP
  Orchestrator --> PG
  Valkey -. Celery Beat .-> Orchestrator
```

---

## 2. Technology Stack

| Layer | Technology | Role |
| --- | --- | --- |
| **Frontend Framework** | Next.js `16.1.6` (App Router, Turbopack), React `19.2.3` | SSR/CSR dashboard, marketing site, API route handlers, proxy middleware |
| **Language & Styling** | TypeScript `5.x`, Tailwind CSS `4`, `clsx`, `tailwind-merge` | Typed UI, dark/light themes, design tokens |
| **Motion & Content** | GSAP `3.14`, Lenis, Lottie, Swiper, `react-markdown`, `gray-matter` | Animations, carousels, blog/case-study Markdown rendering |
| **Backend API** | FastAPI (async), Uvicorn / Gunicorn, Pydantic v2 | Multi-tenant REST API, OpenAPI docs, background task dispatch |
| **ORM & Database** | SQLAlchemy 2.0 Async, `asyncpg` (Postgres), `aiosqlite` (tests) | Neon / Render / Amazon RDS PostgreSQL with URL normalization & `sync_schema()` |
| **Task Execution** | Celery + Valkey/Redis + Inline `asyncio` fallback | Shared execution via `pipeline_runner.py` |
| **Authentication** | **Arlo Auth** (`https://auth.arlotechnologies.in/docs`) + local HS256 JWT | Email/password + verification, Google/GitHub PKCE, TOTP 2FA, RS256 JWKS, device sessions |
| **Cryptography & Security** | `PyJWT`, `cryptography` (Fernet + RSA-2048), HMAC-SHA256, `dkimpy` | Credential encryption, DKIM signing, webhook signatures, SSRF URL guards |
| **Email Transport** | `smtplib` (STARTTLS/SSL), `imaplib`, Gmail/Outlook OAuth, Direct-to-MX (`dnspython`) | Relay or self-hosted delivery, VERP bounces, DSN parsing, RFC 8058 unsubscribe |
| **AI Inference** | Groq Cloud API (`openai/gpt-oss-120b` configurable) | Email triage, ICP scoring, template/A-B generation, Copilot, Reply Agent (w/ deterministic fallbacks) |
| **Billing** | Stripe / Local Mock adapter | Plans, subscriptions, entitlements, monthly email send quotas |
| **Deployment** | Vercel (frontend), Render Blueprint / AWS App Runner / Docker Compose (backend) | Multi-cloud production ready |

---

## 3. Authentication Stack (Arlo Auth)

Per **`https://auth.arlotechnologies.in/docs`**:
- `@arlo-auth/js` is in preview and not published to npm; frontend calls Arlo Auth REST routes (`/api/v1/auth/*`) directly via `src/lib/arlo-auth.ts`.
- **Frontend Session Flow**:
  1. Sign-in / Sign-up / OAuth PKCE (`/sign-in`, `/sign-up`, `/auth/callback`, `/forgot-password`) obtain `{ access_token, refresh_token, expires_in, user }`.
  2. Tokens are stored in `HttpOnly`, `SameSite=Lax` (`Secure` in prod) cookies via `POST /api/auth/arlo/session`.
  3. `GET /api/auth/arlo/session` checks `/api/v1/auth/me` and silently rotates tokens once via `POST /api/v1/auth/refresh` on expiry (15-min access token lifetime).
  4. `ArloAuthContext` syncs user identity to FastAPI `POST /api/v1/auth/arlo/sync`, provisioning/resolving local `User` + `Organization` + `Workspace`.
  5. `/settings/security` exposes TOTP 2FA enrollment/enable/disable/recovery-code regeneration and active device listing/revocation.
  6. `src/proxy.ts` enforces cookie-based route protection across non-public routes (skipped only when `DEMO_MODE=true` in non-production).
- **Backend Verification Flow** (`backend/app/services/arlo_auth_service.py`):
  - Controlled by `AUTH_PROVIDER` (`both` | `arlo` | `local`).
  - **RS256 `at+jwt`**: verified locally using `{ARLO_API_URL}/api/v1/environments/{ARLO_CLIENT_ID}/.well-known/jwks.json` (5-min cache, forced single refetch on unknown `kid`, strict `iss`, `aud`, `exp`, `sub`, `sid`, `leeway=30`).
  - **Revocation / HS512 fallback**: uses `POST /api/v1/server/tokens/verify` when `ARLO_SECRET_KEY` is configured, else `GET /api/v1/auth/me`.
  - **Public Config**: `GET /api/v1/auth/config` never leaks `ARLO_SECRET_KEY`.
  - **Database Fields**: nullable `users.auth_provider` and `users.external_auth_id` (indexed).

---

## 4. Unified Engine Pipelines (7 Pipelines)

Implemented in `backend/app/services/pipeline_runner.py`, shared identically by Celery Beat (`worker.py`), inline fallback (`bulk_sender.inline_worker_loop`), and manual API triggers (`POST /api/v1/pipelines/run`).

| Pipeline | Default Cadence | Responsibility |
| --- | --- | --- |
| `campaign_scheduler` | `60s` | Enforces `sending_days`, `sending_window_start`/`end`, `timezone` (incl. overnight windows), `daily_limit`; assigns A/B `ExperimentVariant`s; builds backend one-click unsubscribe URLs; auto-completes finished campaigns with notifications. |
| `broadcast_dispatcher` | `30s` | Dispatches due `SCHEDULED` broadcasts into `emails` and marks finished `SENDING` broadcasts `SENT`. |
| `bulk_sender` | `10s` / `bulk_cycle_seconds` | Claims due `QUEUED` rows (`FOR UPDATE SKIP LOCKED`, priority-ordered: transactional `10` > broadcast `2` > campaign `0`), enforces warm-up & domain caps, sends via SMTP/DKIM/direct-MX with `cc`/`bcc`/`headers`/`tags`/`attachments`, records events atomically, suppresses hard bounces, checks reputation bounce-rate safety, releases `mailbox.sent_today` on `unsendable`. |
| `webhook_dispatcher` | `15s` | Delivers queued HMAC-SHA256 email-event webhooks concurrently with exponential backoff up to `webhook_max_attempts`. |
| `mailbox_sync` | `300s` | Syncs Gmail/Outlook OAuth & IMAP (`asyncio.to_thread`), persists refreshed OAuth access tokens & expiry, parses DSN bounce notices, auto-analyzes newly arrived inbound emails. |
| `ai_email_analysis` | `120s` | Batch-classifies unprocessed inbound emails via Groq/heuristics, creates notifications, publishes `INTERESTED_REPLY`/`MEETING_REPLY` events, invokes AI Reply Agent. |
| `daily_maintenance` | `86400s` | Resets `mailbox.sent_today`, recovers stale `SENDING`/`DELIVERING` rows, finalizes completed campaigns. |

Observability: Every tick persists a `pipeline_runs` row and updates in-memory telemetry exposed via `GET /api/v1/pipelines/status` and `/pipelines`.

---

## 5. Resend-Compatible Email Platform API

| Method | Endpoint | Auth / Scope | Notes |
| --- | --- | --- | --- |
| `POST` | `/api/v1/emails` | `emails:send` | `from`, `to`, `cc`, `bcc`, `reply_to`, `subject`, `html`, `text`, `headers`, `tags`, `attachments` (std + inline `content_id`, max 10 / 5 MB), `template_id`, `variables`, `scheduled_at`, `track_opens`, `track_clicks`, `Idempotency-Key` |
| `POST` | `/api/v1/emails/batch` | `emails:send` | Up to 100 emails per call with per-item idempotency |
| `GET` | `/api/v1/emails` | `emails:read` | Filter by `status` (incl. `SCHEDULED`/`CANCELLED`), `category`, `tag` (`name` or `name:value`), pagination |
| `GET` | `/api/v1/emails/{id}` | `emails:read` | Full status, recipients, tags, schedule, opens/clicks |
| `PATCH` | `/api/v1/emails/{id}` | `emails:send` | Reschedule queued/scheduled email |
| `POST` | `/api/v1/emails/{id}/cancel` | `emails:send` | Cancel before send (preserves Postgres `EmailStatus` enum via `FAILED` + `cancelled_at`) |
| `POST` | `/api/v1/emails/{id}/resend` | `emails:send` | Queue a fresh copy |
| `GET` | `/api/v1/emails/{id}/events` | `emails:read` | Delivery & engagement event timeline |
| `GET/POST/DELETE` | `/api/v1/audiences` | `audiences:read/write` or JWT | Audience CRUD with contact & unsubscribe counts |
| `GET/POST/PATCH/DELETE` | `/api/v1/audiences/{id}/contacts` | `audiences:read/write` or JWT | Upsert, `/contacts/bulk` (up to 5,000), unsubscribe toggle |
| `GET/POST/PATCH/DELETE` | `/api/v1/broadcasts` | `broadcasts:read/write` or JWT | Draft/schedule, `/send`, `/cancel`, live open/click/status breakdown |
| `GET/POST/PATCH/DELETE` | `/api/v1/domains` | JWT | SPF/DKIM/DMARC verification, warm-up, `POST /{id}/rotate-dkim`, relay vs direct-to-MX |
| `GET/PATCH/DELETE` | `/api/v1/webhooks` | JWT | HMAC-SHA256 endpoints, SSRF checks, `GET /{id}/deliveries`, `POST /deliveries/{id}/replay` |
| `GET/POST/PATCH/DELETE` | `/api/v1/templates` | JWT | Template library, AI generation, `POST /{id}/preview` |
| `GET/POST` | `/api/v1/email-logs` | JWT | Dashboard logs, deliverability stats, `/cancel`, `/resend` |
| `GET/POST` | `/api/v1/pipelines/*` | JWT | Live status snapshot + manual pipeline run triggers |
| `POST` | `/api/v1/inbound/resend` | Svix HMAC | Bounce, complaint, and delivered ingestion |

---

## 6. Key Database Tables Added in Recent Releases
- `emails` (extended with nullable `cc_emails`, `bcc_emails`, `custom_headers`, `tags`, `attachments_json`, `template_id`, `broadcast_id`, `cancelled_at`)
- `users` (extended with nullable `auth_provider`, `external_auth_id`)
- `audiences` & `audience_contacts` (unique `(audience_id, email)`)
- `broadcasts` (`DRAFT` | `SCHEDULED` | `SENDING` | `SENT` | `CANCELLED`)
- `pipeline_runs` (`SUCCESS` | `ERROR` | `SKIPPED`, indexed by `(pipeline_name, started_at)`)

Schema synchronization runs automatically via `sync_schema()` in FastAPI `lifespan()` and is verified live on Neon PostgreSQL.

---

## 7. Deployment Targets
- **Frontend**: Vercel (`vercel.json`) — Next.js 16 build generates **101 routes**.
- **Backend**: Render Blueprint (`render.yaml`: web API + Celery worker/beat + Valkey + Postgres) or AWS App Runner (`apprunner.yaml`: Gunicorn/Uvicorn + Amazon RDS PostgreSQL + Amazon SES SMTP).
- **Database**: Neon PostgreSQL, Render PostgreSQL, or Amazon RDS PostgreSQL (`DATABASE_URL` auto-normalized for `asyncpg`).
