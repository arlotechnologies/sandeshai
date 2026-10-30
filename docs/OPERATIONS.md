# Nexsas AI Outreach — Production Operator Runbook (`OPERATIONS.md`)

This runbook documents operational procedures for deploying, maintaining, monitoring, and restoring the hosted multi-tenant AI Outreach SaaS.

---

## 1. Service Deployment & Restart

### Build & Container Management
To deploy or restart production services using Docker Compose:
```bash
# Pull latest code and build production containers
docker compose -f docker-compose.prod.yml build

# Start services in background
docker compose -f docker-compose.prod.yml up -d

# Verify container health status
docker compose -f docker-compose.prod.yml ps
```

### Order of Startup Dependencies
1. `postgresql` (PostgreSQL Database)
2. `valkey` (Queue & Cache)
3. `ollama` (Local AI Inference)
4. `minio` (Private Object Storage)
5. `n8n` (Self-hosted Workflow Engine)
6. `backend` (FastAPI REST API)
7. `celery_worker` & `celery_beat` (Background Task Processor)
8. `frontend` (Next.js SaaS Web Interface)

---

## 2. Database Migrations & Maintenance

To run database migrations:
```bash
# Execute Alembic migrations
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

### Rollback Procedure
If a database migration fails:
1. Enable Emergency Stop (`PAUSE ALL OUTBOUND EMAIL`).
2. Restore latest verified PostgreSQL dump using `BackupService` restore procedures:
   ```bash
   pg_restore -h pg-db-host -U nexsas_db_user -d nexsas_prod --clean backup_snapshot.dump
   ```

---

## 3. Queue & Worker Monitoring

### Checking Celery Worker & Beat Status
```bash
# Check worker logs
docker compose -f docker-compose.prod.yml logs -f celery_worker

# Check Celery Beat scheduler logs
docker compose -f docker-compose.prod.yml logs -f celery_beat
```

---

## 4. Emergency Email Stop & Abuse Signals

### Immediate Outbound Email Freeze
If an emergency security incident or provider issue occurs, trigger the platform-wide emergency stop:
```bash
curl -X POST https://api.yourdomain.com/api/v1/platform-admin/emergency-pause-toggle \
  -H "Authorization: Bearer <PLATFORM_ADMIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{"pause_all_outbound": true}'
```

---

## 5. Automated Backups & Restore Testing

### Triggering Manual Database Backup
Backups are created into `s3-private-backups` bucket. To execute manual backup:
```bash
curl -X POST https://api.yourdomain.com/api/v1/platform-admin/readiness
```

---

## 6. Secret Rotation Procedure

To rotate `ENCRYPTION_KEY` or `AUTH_SECRET`:
1. Generate new Fernet key string.
2. Update `.env.production` on backend server.
3. Restart `backend` and `celery_worker` containers.
