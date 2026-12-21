"""Public Recipient Unsubscribe API Endpoint."""

from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.models import CampaignActivity, CampaignLead, Lead, LeadStatus, SuppressionList
from app.utils.unsubscribe import verify_unsubscribe_token

router = APIRouter(tags=["Public Unsubscribe"])


class UnsubscribeConfirmRequest(BaseModel):
    reason: str = "UNSUBSCRIBED"


@router.get("/unsubscribe/{token}")
async def verify_unsubscribe_page_data(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """Verify cryptographic unsubscribe token and return opt-out confirmation data."""
    data = verify_unsubscribe_token(token)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired unsubscribe link")

    ws_id, lead_id, email = data
    return {"valid": True, "email": email, "token": token}


@router.post("/unsubscribe/{token}")
async def process_unsubscribe(
    token: str,
    body: UnsubscribeConfirmRequest,
    db: AsyncSession = Depends(get_db),
):
    """Process recipient opt-out: Add to suppression list, update Lead status, and cancel pending campaign steps."""
    data = verify_unsubscribe_token(token)
    if not data:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired unsubscribe link")

    ws_id_str, lead_id_str, email = data
    ws_id = UUID(ws_id_str)
    lead_id = UUID(lead_id_str)

    # 1. Add/Update Suppression List
    supp_stmt = select(SuppressionList).where(SuppressionList.workspace_id == ws_id, SuppressionList.email == email)
    supp_res = await db.execute(supp_stmt)
    existing_supp = supp_res.scalar_one_or_none()

    if not existing_supp:
        db.add(SuppressionList(
            workspace_id=ws_id,
            email=email,
            reason=body.reason or "UNSUBSCRIBED",
            source="UNSUBSCRIBE_LINK",
        ))

    # 2. Update Lead status
    lead_stmt = select(Lead).where(Lead.id == lead_id, Lead.workspace_id == ws_id)
    lead_res = await db.execute(lead_stmt)
    lead = lead_res.scalar_one_or_none()
    if lead:
        lead.status = LeadStatus.UNSUBSCRIBED

    # 3. Cancel all pending campaign steps for this lead
    cleads_stmt = select(CampaignLead).where(CampaignLead.lead_id == lead_id, CampaignLead.workspace_id == ws_id)
    cleads_res = await db.execute(cleads_stmt)
    for clead in cleads_res.scalars().all():
        clead.status = "SUPPRESSED"
        clead.stop_reason = "Recipient unsubscribed"

        db.add(CampaignActivity(
            workspace_id=ws_id,
            campaign_id=clead.campaign_id,
            type="LEAD_SUPPRESSED",
            description=f"Recipient {email} unsubscribed via opt-out link.",
        ))

    await db.commit()
    return {"status": "success", "message": f"Successfully unsubscribed {email} from future communications."}
