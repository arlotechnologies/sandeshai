"""AI reply agent: policy (how much it may do on its own) and the drafts it produced."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AgentPolicy, AuditLog, Email, ReplyDraft, User
from app.services import reply_agent

router = APIRouter(prefix="/agent", tags=["AI Reply Agent"])

MODES = ("OFF", "APPROVAL", "AUTO")


class PolicyUpdate(BaseModel):
    mode: Optional[str] = None
    auto_intents: Optional[List[str]] = None
    min_confidence: Optional[float] = Field(None, ge=0.5, le=1.0)
    max_auto_per_day: Optional[int] = Field(None, ge=0, le=5000)
    always_escalate_keywords: Optional[List[str]] = None
    company_context: Optional[str] = Field(None, max_length=8000)
    tone: Optional[str] = Field(None, max_length=100)


class ApprovePayload(BaseModel):
    subject: Optional[str] = Field(None, max_length=512)
    body: Optional[str] = Field(None, max_length=20000)


def _policy_dict(p: reply_agent.PolicyView) -> Dict[str, Any]:
    return {"mode": p.mode, "auto_intents": list(p.auto_intents), "min_confidence": p.min_confidence, "max_auto_per_day": p.max_auto_per_day,
            "always_escalate_keywords": list(p.escalate_keywords), "company_context": p.company_context, "tone": p.tone}


def _draft_dict(d: ReplyDraft, delivery: Optional[str] = None) -> Dict[str, Any]:
    return {"id": str(d.id), "email_message_id": str(d.email_message_id), "lead_id": str(d.lead_id) if d.lead_id else None, "to_email": d.to_email,
            "subject": d.subject, "body": d.body, "intent": d.intent, "confidence": d.confidence, "generated_by": d.generated_by, "status": d.status,
            "reason": d.reason, "auto_sent": d.auto_sent, "delivery_status": delivery, "created_at": d.created_at.isoformat() if d.created_at else None,
            "decided_at": d.decided_at.isoformat() if d.decided_at else None}


@router.get("/policy", response_model=dict)
async def get_policy(workspace_id: UUID = Query(...), db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    return _policy_dict(await reply_agent.load_policy(db, workspace_id))


@router.put("/policy", response_model=dict)
async def update_policy(payload: PolicyUpdate, workspace_id: UUID = Query(...), db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    if payload.mode is not None and payload.mode not in MODES:
        raise HTTPException(status_code=422, detail=f"mode must be one of {', '.join(MODES)}")
    row = (await db.execute(select(AgentPolicy).where(AgentPolicy.workspace_id == workspace_id))).scalar_one_or_none()
    if row is None:
        row = AgentPolicy(workspace_id=workspace_id)
        db.add(row)
    changes = payload.model_dump(exclude_none=True)
    for k, v in changes.items():
        setattr(row, k, v)
    if changes.get("mode") == "AUTO" and not (row.company_context or "").strip():
        raise HTTPException(status_code=422, detail="Add company_context (what you sell, FAQs, booking link) before enabling AUTO: the agent may only use facts you give it.")
    db.add(AuditLog(workspace_id=workspace_id, user_id=user.id, action="AGENT_POLICY_UPDATED", details={k: v for k, v in changes.items() if k != "company_context"}))
    await db.commit()
    return _policy_dict(await reply_agent.load_policy(db, workspace_id))


@router.get("/drafts", response_model=List[dict])
async def list_drafts(workspace_id: UUID = Query(...), status_filter: Optional[str] = Query(None, alias="status"), limit: int = Query(50, ge=1, le=200),
                      db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(ReplyDraft).where(ReplyDraft.workspace_id == workspace_id)
    if status_filter:
        stmt = stmt.where(ReplyDraft.status == status_filter.upper())
    rows = (await db.execute(stmt.order_by(ReplyDraft.created_at.desc()).limit(limit))).scalars().all()
    emails = {e.id: e.status.value for e in (await db.execute(select(Email).where(Email.id.in_([r.sent_email_id for r in rows if r.sent_email_id])))).scalars()} if rows else {}
    return [_draft_dict(r, emails.get(r.sent_email_id)) for r in rows]


async def _draft_for(db: AsyncSession, draft_id: UUID, user: User) -> ReplyDraft:
    d = (await db.execute(select(ReplyDraft).where(ReplyDraft.id == draft_id))).scalar_one_or_none()
    if not d:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    await verify_workspace_access(workspace_id=d.workspace_id, user=user, db=db)
    return d


@router.post("/drafts/{draft_id}/approve", response_model=dict)
async def approve_draft(draft_id: UUID, payload: Optional[ApprovePayload] = None, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    """Send the draft (optionally edited). The send goes through the normal queue: threaded, retried, suppression-checked."""
    d = await _draft_for(db, draft_id, user)
    try:
        await reply_agent.send_draft(db, d, user_id=user.id, body=payload.body if payload else None, subject=payload.subject if payload else None)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    db.add(AuditLog(workspace_id=d.workspace_id, user_id=user.id, action="AGENT_REPLY_APPROVED", details={"draft_id": str(d.id), "to": d.to_email}))
    await db.commit()
    return _draft_dict(d)


@router.post("/drafts/{draft_id}/reject", response_model=dict)
async def reject_draft(draft_id: UUID, db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user_from_header)):
    d = await _draft_for(db, draft_id, user)
    if d.status != "PENDING_APPROVAL":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Draft is {d.status}")
    d.status, d.decided_by, d.decided_at = "REJECTED", user.id, datetime.utcnow()
    await db.commit()
    return _draft_dict(d)
