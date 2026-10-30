"""Unified Inbox & Priority Inbox API Endpoints — Real Synced Emails, AI Intelligence & Dispatch."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import AuditLog, EmailAnalysis, EmailMessage, Mailbox, User
from app.services.email_analysis_service import EmailAnalysisService
from app.services.smtp_service import SMTPService

router = APIRouter(prefix="/inbox", tags=["Unified Inbox & Priority Engine"])


class ReplyPayload(BaseModel):
    subject: Optional[str] = None
    body_text: str = Field(..., min_length=1)
    to_email: Optional[str] = None


def _format_email_response(msg: EmailMessage, analysis: Optional[EmailAnalysis] = None) -> Dict[str, Any]:
    """Format EmailMessage and its EmailAnalysis into a clean, uniform payload."""
    ana_dict = None
    if analysis:
        ana_dict = {
            "intent": analysis.intent,
            "sentiment": analysis.sentiment,
            "priority": analysis.priority,
            "urgency_score": analysis.urgency_score,
            "buying_signals": analysis.buying_signals,
            "meeting_requested": analysis.meeting_requested,
            "followup_needed": analysis.followup_needed,
            "objections": analysis.objections,
            "questions": analysis.questions,
            "unsubscribe_requested": analysis.unsubscribe_requested,
            "positive_reply": analysis.positive_reply,
            "negative_reply": analysis.negative_reply,
            "short_summary": analysis.short_summary,
            "key_points": analysis.key_points,
            "requested_action": analysis.requested_action,
            "recommended_response": analysis.recommended_response,
            "confidence_score": analysis.confidence_score,
            "model_used": analysis.model_used,
            "analyzed_at": analysis.analyzed_at.isoformat() if analysis.analyzed_at else None,
        }

    return {
        "id": str(msg.id),
        "workspace_id": str(msg.workspace_id),
        "mailbox_id": str(msg.mailbox_id),
        "provider_message_id": msg.provider_message_id,
        "thread_id": msg.thread_id,
        "from_email": msg.from_email,
        "from_name": msg.from_name,
        "to_emails": msg.to_emails,
        "cc_emails": msg.cc_emails,
        "bcc_emails": msg.bcc_emails,
        "reply_to": msg.reply_to,
        "subject": msg.subject or "(No Subject)",
        "body_text": msg.body_text,
        "body_html": msg.body_html,
        "snippet": msg.snippet or (msg.body_text[:180] if msg.body_text else ""),
        "folder": msg.folder,
        "labels": msg.labels,
        "is_read": msg.is_read,
        "is_starred": msg.is_starred,
        "is_archived": msg.is_archived,
        "is_spam": msg.is_spam,
        "is_sent": msg.is_sent,
        "has_attachments": msg.has_attachments,
        "attachments": msg.attachments,
        "message_date": msg.message_date.isoformat() if msg.message_date else None,
        "created_at": msg.created_at.isoformat() if msg.created_at else None,
        "analysis": ana_dict,
    }


@router.get("/stats")
async def get_inbox_stats(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get live inbox statistics calculated directly from workspace database."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # Total emails
    total_stmt = select(func.count(EmailMessage.id)).where(EmailMessage.workspace_id == workspace_id)
    total_res = await db.execute(total_stmt)
    total_count = total_res.scalar() or 0

    # Unread count
    unread_stmt = select(func.count(EmailMessage.id)).where(
        EmailMessage.workspace_id == workspace_id,
        EmailMessage.is_read == False,
        EmailMessage.is_archived == False,
    )
    unread_res = await db.execute(unread_stmt)
    unread_count = unread_res.scalar() or 0

    # Priority count (Critical, High, Meeting Request, Interested, Needs Followup)
    priority_stmt = (
        select(func.count(EmailMessage.id))
        .join(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
        .where(
            EmailMessage.workspace_id == workspace_id,
            EmailAnalysis.priority.in_(["CRITICAL", "HIGH", "MEETING_REQUEST", "INTERESTED", "NEEDS_FOLLOWUP", "CUSTOMER_REPLY"]),
            EmailMessage.is_archived == False,
        )
    )
    priority_res = await db.execute(priority_stmt)
    priority_count = priority_res.scalar() or 0

    # Meetings requested
    meetings_stmt = (
        select(func.count(EmailAnalysis.id))
        .where(EmailAnalysis.workspace_id == workspace_id, EmailAnalysis.meeting_requested == True)
    )
    meetings_res = await db.execute(meetings_stmt)
    meetings_count = meetings_res.scalar() or 0

    # Positive replies
    pos_stmt = (
        select(func.count(EmailAnalysis.id))
        .where(EmailAnalysis.workspace_id == workspace_id, EmailAnalysis.sentiment == "POSITIVE")
    )
    pos_res = await db.execute(pos_stmt)
    positive_count = pos_res.scalar() or 0

    return {
        "total_messages": total_count,
        "unread_count": unread_count,
        "priority_count": priority_count,
        "meetings_requested": meetings_count,
        "positive_replies": positive_count,
    }


@router.get("/priority", response_model=List[Dict[str, Any]])
async def get_priority_inbox(
    workspace_id: UUID = Query(...),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get curated Priority Inbox items (Important conversations, Meeting requests, High priority, Interested)."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(EmailMessage, EmailAnalysis)
        .outerjoin(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
        .where(
            EmailMessage.workspace_id == workspace_id,
            EmailMessage.is_archived == False,
            or_(
                EmailAnalysis.priority.in_(["CRITICAL", "HIGH", "MEETING_REQUEST", "INTERESTED", "NEEDS_FOLLOWUP", "CUSTOMER_REPLY"]),
                EmailAnalysis.meeting_requested == True,
                EmailAnalysis.followup_needed == True,
            ),
        )
        .order_by(EmailMessage.message_date.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    res = await db.execute(stmt)
    rows = res.all()

    out = []
    for msg, analysis in rows:
        out.append(_format_email_response(msg, analysis))
    return out


@router.get("/messages", response_model=List[Dict[str, Any]])
async def list_messages(
    workspace_id: UUID = Query(...),
    folder: Optional[str] = None,
    filter_type: Optional[str] = None, # all, unread, starred, positive, negative, priority, archived, sent
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List synced email messages with full filters and AI intelligence."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(EmailMessage, EmailAnalysis)
        .outerjoin(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
        .where(EmailMessage.workspace_id == workspace_id)
    )

    # Filter logic
    if filter_type == "unread":
        stmt = stmt.where(EmailMessage.is_read == False, EmailMessage.is_archived == False)
    elif filter_type == "starred":
        stmt = stmt.where(EmailMessage.is_starred == True)
    elif filter_type == "archived":
        stmt = stmt.where(EmailMessage.is_archived == True)
    elif filter_type == "sent":
        stmt = stmt.where(EmailMessage.is_sent == True)
    elif filter_type == "positive":
        stmt = stmt.where(EmailAnalysis.sentiment == "POSITIVE", EmailMessage.is_archived == False)
    elif filter_type == "negative":
        stmt = stmt.where(EmailAnalysis.sentiment == "NEGATIVE", EmailMessage.is_archived == False)
    elif filter_type == "priority":
        stmt = stmt.where(
            EmailAnalysis.priority.in_(["CRITICAL", "HIGH", "MEETING_REQUEST", "INTERESTED", "NEEDS_FOLLOWUP"]),
            EmailMessage.is_archived == False,
        )
    else:
        if not folder:
            stmt = stmt.where(EmailMessage.is_archived == False)

    if folder:
        stmt = stmt.where(EmailMessage.folder == folder.upper())

    if search:
        search_like = f"%{search}%"
        stmt = stmt.where(
            or_(
                EmailMessage.subject.ilike(search_like),
                EmailMessage.from_email.ilike(search_like),
                EmailMessage.from_name.ilike(search_like),
                EmailMessage.snippet.ilike(search_like),
            )
        )

    stmt = stmt.order_by(EmailMessage.message_date.desc()).offset((page - 1) * page_size).limit(page_size)

    res = await db.execute(stmt)
    rows = res.all()

    out = []
    for msg, analysis in rows:
        out.append(_format_email_response(msg, analysis))
    return out


@router.get("/messages/{id}", response_model=Dict[str, Any])
async def get_message_detail(
    id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Get single message detail with full AI analysis and auto-triggers analysis if missing."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(EmailMessage, EmailAnalysis)
        .outerjoin(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
        .where(EmailMessage.id == id, EmailMessage.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    row = res.first()

    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Email message not found")

    msg, analysis = row

    # If not yet analyzed, trigger on-demand analysis
    if not analysis:
        analysis = await EmailAnalysisService.analyze_email(db, msg.id)

    return _format_email_response(msg, analysis)


@router.patch("/messages/{id}/read")
async def toggle_read_status(
    id: UUID,
    is_read: bool = Query(...),
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Mark email message as read or unread."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(EmailMessage).where(EmailMessage.id == id, EmailMessage.workspace_id == workspace_id)
    res = await db.execute(stmt)
    msg = res.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")

    msg.is_read = is_read
    await db.commit()
    return {"id": str(msg.id), "is_read": msg.is_read}


@router.patch("/messages/{id}/star")
async def toggle_star_status(
    id: UUID,
    is_starred: bool = Query(...),
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Star or unstar email message."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(EmailMessage).where(EmailMessage.id == id, EmailMessage.workspace_id == workspace_id)
    res = await db.execute(stmt)
    msg = res.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")

    msg.is_starred = is_starred
    await db.commit()
    return {"id": str(msg.id), "is_starred": msg.is_starred}


@router.patch("/messages/{id}/archive")
async def toggle_archive_status(
    id: UUID,
    is_archived: bool = Query(...),
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Archive or unarchive email message."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    stmt = select(EmailMessage).where(EmailMessage.id == id, EmailMessage.workspace_id == workspace_id)
    res = await db.execute(stmt)
    msg = res.scalar_one_or_none()
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")

    msg.is_archived = is_archived
    await db.commit()
    return {"id": str(msg.id), "is_archived": msg.is_archived}


@router.post("/messages/{id}/reply")
async def send_email_reply(
    id: UUID,
    body: ReplyPayload,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Send an outbound reply through the connected mailbox of the message."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(EmailMessage).where(EmailMessage.id == id, EmailMessage.workspace_id == workspace_id)
    res = await db.execute(stmt)
    orig_msg = res.scalar_one_or_none()
    if not orig_msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Original message not found")

    # Fetch mailbox
    mb_stmt = select(Mailbox).where(Mailbox.id == orig_msg.mailbox_id)
    mb_res = await db.execute(mb_stmt)
    mailbox = mb_res.scalar_one_or_none()
    if not mailbox:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Associated mailbox not found")

    recipient = body.to_email or orig_msg.reply_to or orig_msg.from_email
    subject = body.subject or (f"Re: {orig_msg.subject}" if not orig_msg.subject.startswith("Re:") else orig_msg.subject)

    # Dispatch email via SMTP
    success, msg_id, err_msg = SMTPService.send_email(
        from_email=mailbox.email,
        from_name=mailbox.from_name,
        to_email=recipient,
        subject=subject,
        body_text=body.body_text,
        smtp_host=mailbox.smtp_host,
        smtp_port=mailbox.smtp_port or 587,
        username=mailbox.username or mailbox.email,
        encrypted_password=mailbox.encrypted_password or "",
        encryption=mailbox.smtp_encryption or "TLS",
    )

    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Failed to dispatch reply: {err_msg}")

    # Record sent message into EmailMessage
    sent_msg = EmailMessage(
        workspace_id=workspace_id,
        mailbox_id=mailbox.id,
        provider_message_id=msg_id or str(UUID(int=0)),
        thread_id=orig_msg.thread_id or orig_msg.provider_message_id,
        from_email=mailbox.email,
        from_name=mailbox.from_name,
        to_emails=[recipient],
        subject=subject,
        body_text=body.body_text,
        folder="SENT",
        labels=["SENT"],
        is_read=True,
        is_sent=True,
        message_date=datetime.utcnow(),
    )
    db.add(sent_msg)

    # Mark original message as read
    orig_msg.is_read = True

    db.add(AuditLog(
        workspace_id=workspace_id,
        user_id=user.id,
        action="INBOX_REPLY_SENT",
        details={"reply_to_id": str(orig_msg.id), "recipient": recipient, "subject": subject},
    ))

    await db.commit()
    return {"success": True, "message_id": msg_id, "sent_to": recipient}
