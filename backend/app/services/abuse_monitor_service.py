"""Outreach Abuse Monitoring & Safety Signal Service."""

import logging
from typing import Any, Dict, Tuple
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import Campaign, CampaignStatus, Organization, PlatformAlert, Workspace

logger = logging.getLogger(__name__)

# Configurable Safety Signal Thresholds
MAX_PERMISSIBLE_BOUNCE_RATE = 10.0 # 10% max bounce rate
MAX_PERMISSIBLE_UNSUB_RATE = 5.0 # 5% max unsubscribe rate


class AbuseMonitorService:
    """Outreach Abuse & Reputation Safety Monitor."""

    @staticmethod
    async def process_outreach_signals(
        db: AsyncSession,
        workspace_id: UUID,
        total_sent: int,
        bounce_count: int,
        unsubscribe_count: int = 0,
    ) -> Tuple[str, Dict[str, Any]]:
        """Evaluate outreach metrics against safety signals and auto-pause abusive campaigns."""
        if total_sent < 20: # Require baseline sample size before flagging
            return "NORMAL", {"status": "INSUFFICIENT_SAMPLE"}

        bounce_rate = (bounce_count / total_sent) * 100.0
        unsub_rate = (unsubscribe_count / total_sent) * 100.0

        safety_state = "NORMAL"
        alert_needed = False
        alert_title = ""
        alert_desc = ""
        severity = "INFO"

        if bounce_rate >= MAX_PERMISSIBLE_BOUNCE_RATE:
            safety_state = "RESTRICTED"
            alert_needed = True
            severity = "CRITICAL"
            alert_title = f"High Bounce Signal Flagged ({bounce_rate:.1f}%)"
            alert_desc = f"Workspace {workspace_id} triggered high bounce signal ({bounce_count}/{total_sent} emails bounced). Outreach paused automatically."

        elif unsub_rate >= MAX_PERMISSIBLE_UNSUB_RATE:
            safety_state = "REVIEW"
            alert_needed = True
            severity = "WARNING"
            alert_title = f"High Unsubscribe Rate ({unsub_rate:.1f}%)"
            alert_desc = f"Workspace {workspace_id} recorded elevated unsubscribe frequency ({unsubscribe_count}/{total_sent}). Outreach state changed to REVIEW."

        if alert_needed:
            # 1. Update Organization safety state
            ws_stmt = select(Workspace).where(Workspace.id == workspace_id)
            ws_res = await db.execute(ws_stmt)
            ws = ws_res.scalar_one_or_none()
            if ws:
                org_stmt = select(Organization).where(Organization.id == ws.organization_id)
                org_res = await db.execute(org_stmt)
                org = org_res.scalar_one_or_none()
                if org:
                    org.outreach_safety_state = safety_state

            # 2. Pause active campaigns in workspace
            cmp_stmt = select(Campaign).where(Campaign.workspace_id == workspace_id, Campaign.status == CampaignStatus.ACTIVE)
            cmp_res = await db.execute(cmp_stmt)
            for cmp_obj in cmp_res.scalars().all():
                cmp_obj.status = CampaignStatus.PAUSED

            # 3. Create PlatformAlert
            alert = PlatformAlert(
                type="ABUSE_SIGNAL",
                severity=severity,
                workspace_id=workspace_id,
                organization_id=ws.organization_id if ws else None,
                title=alert_title,
                description=alert_desc,
                status="UNRESOLVED",
            )
            db.add(alert)
            await db.commit()

            logger.warning(f"[AbuseMonitor] {alert_title} for workspace {workspace_id}. Outreach state -> {safety_state}")

        return safety_state, {
            "bounce_rate": bounce_rate,
            "unsubscribe_rate": unsub_rate,
            "safety_state": safety_state,
        }
