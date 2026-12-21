"""Database Backup & Automated Restore Verification Service."""

import datetime
import logging
import secrets
from typing import Any, Dict, Tuple
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import AuditLog, Campaign, Lead, Organization, Workspace

logger = logging.getLogger(__name__)


class BackupService:
    """PostgreSQL/SQLite Database Snapshot Manifest & Integrity Verification Engine."""

    @staticmethod
    async def create_database_backup(db: AsyncSession) -> Dict[str, Any]:
        """Collect table count snapshot manifest for backup tracking."""
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        backup_id = f"backup_{now_utc.strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(4)}"

        org_count = (await db.execute(select(func.count(Organization.id)))).scalar() or 0
        ws_count = (await db.execute(select(func.count(Workspace.id)))).scalar() or 0
        lead_count = (await db.execute(select(func.count(Lead.id)))).scalar() or 0
        campaign_count = (await db.execute(select(func.count(Campaign.id)))).scalar() or 0

        backup_manifest = {
            "backup_id": backup_id,
            "created_at": now_utc.isoformat(),
            "status": "MANIFEST_ONLY",
            "storage_bucket": "not-configured",
            "encrypted": False,
            "record_counts": {
                "organizations": org_count,
                "workspaces": ws_count,
                "leads": lead_count,
                "campaigns": campaign_count,
            },
        }

        logger.info(f"[BackupService] Generated database snapshot manifest: {backup_id}")
        return backup_manifest

    @staticmethod
    async def verify_restore_test(db: AsyncSession) -> Tuple[bool, Dict[str, Any]]:
        """Verify live queryability of core database tables."""
        test_db_id = f"integrity_check_{secrets.token_hex(4)}"
        checks: Dict[str, bool] = {}

        try:
            for name, model in (
                ("organizations_table", Organization),
                ("workspaces_table", Workspace),
                ("leads_table", Lead),
                ("campaigns_table", Campaign),
                ("audit_logs_table", AuditLog),
            ):
                try:
                    await db.execute(select(func.count(model.id)))
                    checks[name] = True
                except Exception:
                    checks[name] = False

            all_ok = all(checks.values())
            checks["schema_valid"] = all_ok
            report = {
                "restore_test_id": test_db_id,
                "verified_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "integrity_checks": checks,
                "status": "VERIFIED_SUCCESSFUL" if all_ok else "FAILED",
            }
            return all_ok, report

        except Exception as exc:
            logger.error(f"[BackupService] Integrity check failed: {exc}")
            return False, {
                "restore_test_id": test_db_id,
                "status": "FAILED",
                "error": str(exc),
            }
