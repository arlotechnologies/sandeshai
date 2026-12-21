# Deploying Sandesh AI (`ai-marketing`) — Vercel, Render & Amazon AWS

> **Important Database Note (PostgreSQL vs. MongoDB Atlas):**
> Sandesh AI's backend uses **SQLAlchemy Async + PostgreSQL (`asyncpg` / `psycopg2`)**, not MongoDB.
> It **cannot** connect directly to MongoDB Atlas without rewriting the entire ORM/schema layer.
> Use **Render PostgreSQL**, **Neon PostgreSQL**, or **Amazon RDS for PostgreSQL**.
> (URLs starting with `postgres://` or `postgresql://` and `?sslmode=require` are auto-normalized for `asyncpg` in `backend/app/database.py`.)

---

## 0. Generate Required Production Secrets

Run locally (never commit these values):

```bash
python -c "import secrets; print('AUTH_SECRET=' + secrets.token_hex(32))"
python -c "import secrets; print('N8N_WEBHOOK_SECRET=' + secrets.token_hex(32))"
python -c "from cryptography.fernet import Fernet; print('ENCRYPTION_KEY=' + Fernet.generate_key().decode())"
```

---

## 1. Deploy Backend on Render (Blueprint)

1. Go to [Render Dashboard](https://dashboard.render.com) → **New** → **Blueprint**.
2. Connect repo `https://github.com/arlotechnologies/sandeshai`.
3. Render reads [`render.yaml`](../render.yaml) and provisions:
   - **`sandesh-api`** (FastAPI + Gunicorn/Uvicorn on dynamic `$PORT`, health check `/api/v1/health/ready`)
   - **`sandesh-worker`** (Celery worker + beat scheduler)
   - **`sandesh-valkey`** (Redis-compatible Key Value store)
   - **`sandesh-postgres`** (Managed PostgreSQL — or override `DATABASE_URL` with your Neon/AWS RDS URL)
4. Fill in the prompted `sync: false` secrets:
   - `ENCRYPTION_KEY`, `N8N_WEBHOOK_SECRET`, `GROQ_API_KEY`
   - `ARLO_API_URL` (`https://auth.arlotechnologies.in`), `ARLO_CLIENT_ID` (`arlo_pub_...`), optional `ARLO_SECRET_KEY` (`arlo_sk_...`)
   - `APP_URL` = your Vercel URL (e.g. `https://sandeshai.vercel.app`)
   - `BACKEND_URL` = your Render API URL (e.g. `https://sandesh-api.onrender.com`)
   - `ALLOWED_CORS_ORIGINS` = `https://sandeshai.vercel.app` (comma-separated if custom domain added)
   - `BULK_SMTP_HOST`, `BULK_SMTP_PORT` (`587`), `BULK_SMTP_USERNAME`, `BULK_SMTP_PASSWORD`, `BULK_SMTP_ENCRYPTION` (`TLS`)
5. Verify: `GET https://<your-render-url>/api/v1/health/ready` returns `{"status":"ready","database":"ok"}`.

---

## 2. Deploy Frontend on Vercel

1. Go to [Vercel](https://vercel.com/new) → import `https://github.com/arlotechnologies/sandeshai`.
2. **Root Directory**: leave as `.` (repo root is `ai-marketing`). Vercel automatically detects [`vercel.json`](../vercel.json) and Next.js 16.
3. Set Environment Variables (Production + Preview):
   - `BACKEND_URL` = `https://<your-render-or-aws-api-url>` (no trailing slash)
   - `NEXT_PUBLIC_API_URL` = `https://<your-render-or-aws-api-url>/api/v1`
   - `NEXT_PUBLIC_DEMO_MODE` = `false` (must stay `false` in production)
   - `NEXT_PUBLIC_ARLO_API_URL` = `https://auth.arlotechnologies.in`
   - `NEXT_PUBLIC_ARLO_CLIENT_ID` = your Arlo Auth **production** public client ID (`arlo_pub_...`)
   - `PLATFORM_ADMIN_EMAILS` = comma-separated operator emails (fails closed if unset)
   - *(In Arlo Auth Console, add `https://<your-vercel-domain>/auth/callback` to allowed return URLs for Google/GitHub PKCE OAuth.)*
4. Deploy and copy the final production URL back into backend `APP_URL` and `ALLOWED_CORS_ORIGINS`.

---

## 3. Amazon AWS Option (App Runner + Amazon SES + Amazon RDS)

### A. Amazon SES (Transactional & Bulk Email SMTP Relay)
1. In AWS Console → **Amazon SES** → verify your sending domain (DKIM + SPF + DMARC) and request production access (out of sandbox).
2. Create SMTP credentials under **SES → SMTP Settings**.
3. Set on Render or AWS App Runner:
   ```env
   EMAIL_MODE=production
   BULK_SMTP_HOST=email-smtp.<region>.amazonaws.com
   BULK_SMTP_PORT=587
   BULK_SMTP_ENCRYPTION=TLS
   BULK_SMTP_USERNAME=<SES SMTP username>
   BULK_SMTP_PASSWORD=<SES SMTP password>
   BULK_RATE_PER_SECOND=14
   BULK_CONNECTIONS=4
   ```

### B. Amazon RDS for PostgreSQL (Alternative to Render Postgres / Neon)
1. Create a PostgreSQL 16 RDS instance with SSL enabled.
2. Set:
   ```env
   DATABASE_URL=postgresql+asyncpg://<user>:<pass>@<rds-endpoint>:5432/nexsas?ssl=require
   DATABASE_URL_SYNC=postgresql://<user>:<pass>@<rds-endpoint>:5432/nexsas?sslmode=require
   ```

### C. AWS App Runner (Alternative to Render Web Service)
1. AWS Console → **App Runner** → **Create Service** → Source: GitHub `arlotechnologies/sandeshai`.
2. **Source Directory**: `backend`, choose **Use a configuration file** (reads [`apprunner.yaml`](../apprunner.yaml)).
3. Add secrets from AWS Secrets Manager / SSM (`DATABASE_URL`, `AUTH_SECRET`, `ENCRYPTION_KEY`, `N8N_WEBHOOK_SECRET`, `GROQ_API_KEY`, `APP_URL`, `BACKEND_URL`, `ALLOWED_CORS_ORIGINS`, `BULK_SMTP_*`).
4. Set health check protocol **HTTP**, path `/api/v1/health/ready`, port `8000`.
5. Update Vercel's `BACKEND_URL` and `NEXT_PUBLIC_API_URL` to the App Runner service URL.

---

## 4. Production Pre-Flight Checklist

- [ ] `ENV_NAME=production` and `DEBUG=false` on backend
- [ ] `NEXT_PUBLIC_DEMO_MODE=false` (or unset) on Vercel
- [ ] Strong unique `AUTH_SECRET`, `ENCRYPTION_KEY`, `N8N_WEBHOOK_SECRET`
- [ ] `PLATFORM_ADMIN_EMAILS` configured on Vercel
- [ ] `ARLO_API_URL`, `ARLO_CLIENT_ID`, and `NEXT_PUBLIC_ARLO_API_URL` / `NEXT_PUBLIC_ARLO_CLIENT_ID` configured (optional `ARLO_SECRET_KEY` on backend only)
- [ ] `https://<your-vercel-domain>/auth/callback` added to Arlo Auth allowed return URLs
- [ ] `ALLOWED_CORS_ORIGINS` matches exact Vercel domain(s)
- [ ] `GET /api/v1/health/ready` returns `200 {"status":"ready","database":"ok"}`
- [ ] Test email sent via Amazon SES / Resend relay and verified in `/email-logs`
