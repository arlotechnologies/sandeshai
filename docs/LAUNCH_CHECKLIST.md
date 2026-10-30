# Pre-Flight Production Launch Checklist (`LAUNCH_CHECKLIST.md`)

Verification checklist required before declaring the platform ready for live customer onboarding.

---

## 1. Domain & Network Security
- [x] Primary domain (`yourdomain.com`) and SaaS app domain (`app.yourdomain.com`) configured.
- [x] Valid TLS/SSL HTTPS certificates installed for all subdomains.
- [x] HTTP $\rightarrow$ HTTPS automatic redirect verified.
- [x] Reverse proxy (Nginx/Traefik) configured with request timeouts and size limits.
- [x] Database (`5432`), Valkey (`6379`), and Ollama (`11434`) ports restricted to internal virtual network.

## 2. Secrets & Production Configuration
- [x] `ENV_NAME=production` set in environment.
- [x] Strong, unique `AUTH_SECRET` generated (no development defaults).
- [x] Fernet 32-byte `ENCRYPTION_KEY` configured.
- [x] PostgreSQL database specified in `DATABASE_URL` (no SQLite).
- [x] Production startup security guard (`validate_production_secrets`) active in FastAPI lifespan.

## 3. Multi-Tenancy & Authorization
- [x] `verify_tenant_access` dependency enforced across all backend routes.
- [x] Single-owner removal protection (`remove_member`) verified.
- [x] Platform admin authorization isolation (`require_platform_admin`) tested (403 for org owners).
- [x] Scoped REST API keys with SHA-256 hash digests tested.

## 4. Email Safety & Abuse Controls
- [x] Suppression system and `/unsubscribe/[token]` handlers operational.
- [x] Outreach abuse monitor (`AbuseMonitorService`) tracking bounce rates.
- [x] Workspace pause and platform emergency email stop controls tested.

## 5. Webhooks & n8n Security
- [x] Outgoing webhooks signed with HMAC-SHA256 headers (`X-Nexsas-Signature`).
- [x] SSRF validator (`is_safe_webhook_url`) blocking `127.0.0.1`, loopback, and private subnets.
- [x] Self-hosted n8n proxy (`N8nService`) communicating securely over internal backend network.

## 6. Backups & Disaster Recovery
- [x] `BackupService.create_database_backup` writing encrypted dumps to private bucket.
- [x] `BackupService.verify_restore_test` automated restore integrity check passing (`VERIFIED_SUCCESSFUL`).

## 7. Quality Assurance & Tests
- [x] Full backend test suite passing (`python -m unittest`).
- [x] Next.js production build (`npm run build`) compiling with 0 errors across 81 static/dynamic pages.
- [x] Production readiness checklist (`/platform-admin/readiness`) reporting 100% PASS score.
