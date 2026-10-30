"""Conversations (Inbox) API routes — Phase 6 implementation."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.config import get_settings
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Conversation, Lead, Message, ReplyCategory, User
from app.schemas.schemas import (
    AIReplyRequest,
    AIReplyResponse,
    ConversationResponse,
    MessageCreate,
    MessageResponse,
    UpdateCategoryRequest,
)

router = APIRouter(prefix="/conversations", tags=["Inbox / Conversations"])

settings = get_settings()


def _build_conversation_response(conv: Conversation, lead: Lead = None) -> dict:
    """Build conversation response with lead context."""
    resp = ConversationResponse.model_validate(conv).model_dump()
    if lead:
        resp["lead_name"] = lead.full_name or lead.email
        resp["lead_email"] = lead.email
        if lead.company:
            resp["lead_company"] = lead.company.name
    resp["messages"] = [MessageResponse.model_validate(m).model_dump() for m in conv.messages]
    return resp


@router.get("", response_model=List[ConversationResponse])
async def list_conversations(
    workspace_id: UUID,
    category: Optional[str] = None,
    search: Optional[str] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List inbox conversations with optional category filter."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.workspace_id == workspace_id)
    )

    if category:
        stmt = stmt.where(Conversation.category == category.upper())

    stmt = stmt.order_by(Conversation.last_message_at.desc())

    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)

    res = await db.execute(stmt)
    conversations = res.scalars().all()

    # Batch fetch leads for context
    lead_ids = [c.lead_id for c in conversations]
    leads_map = {}
    if lead_ids:
        from sqlalchemy.orm import selectinload as sel
        leads_stmt = (
            select(Lead)
            .options(sel(Lead.company))
            .where(Lead.id.in_(lead_ids))
        )
        leads_res = await db.execute(leads_stmt)
        leads_map = {l.id: l for l in leads_res.scalars().all()}

    return [_build_conversation_response(c, leads_map.get(c.lead_id)) for c in conversations]


@router.get("/{id}", response_model=ConversationResponse)
async def get_conversation(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Get a single conversation with all messages."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == id, Conversation.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    conv = res.scalar_one_or_none()

    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    # Fetch lead context
    lead = None
    lead_stmt = select(Lead).options(selectinload(Lead.company)).where(Lead.id == conv.lead_id)
    lead_res = await db.execute(lead_stmt)
    lead = lead_res.scalar_one_or_none()

    return _build_conversation_response(conv, lead)


@router.post("/{id}/messages", response_model=MessageResponse)
async def send_message(
    id: UUID,
    body: MessageCreate,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Send a reply message in a conversation."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(Conversation).where(Conversation.id == id, Conversation.workspace_id == workspace_id)
    res = await db.execute(stmt)
    conv = res.scalar_one_or_none()

    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    message = Message(
        conversation_id=id,
        sender=body.sender,
        subject=body.subject or "",
        content=body.content,
    )
    db.add(message)

    # Update conversation last_message_at
    conv.last_message_at = datetime.utcnow()

    await db.commit()
    await db.refresh(message)

    return MessageResponse.model_validate(message)


@router.patch("/{id}/category", response_model=ConversationResponse)
async def update_category(
    id: UUID,
    body: UpdateCategoryRequest,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Update AI classification category for a conversation."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == id, Conversation.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    conv = res.scalar_one_or_none()

    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    conv.category = body.category.upper()

    await db.commit()
    await db.refresh(conv)

    return _build_conversation_response(conv)


@router.post("/{id}/ai-reply", response_model=AIReplyResponse)
async def generate_ai_reply(
    id: UUID,
    body: AIReplyRequest,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Generate an AI-suggested reply using Ollama."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(Conversation.id == id, Conversation.workspace_id == workspace_id)
    )
    res = await db.execute(stmt)
    conv = res.scalar_one_or_none()

    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    # Build conversation context for AI
    messages_text = "\n".join([
        f"{'Lead' if m.sender == 'lead' else 'You'}: {m.content}"
        for m in conv.messages
    ])

    extra_context = f"\nAdditional context: {body.context}" if body.context else ""

    prompt = f"""You are a professional B2B sales representative. 
Generate a concise, professional reply to continue this email conversation.
Keep the tone warm but professional. Be helpful and move toward a meeting.

Conversation so far:
{messages_text}
{extra_context}

Write ONLY the reply message body (no subject line, no greeting prefix like "Hi"):"""

    # Try Ollama, fall back to template
    try:
        import httpx
        async with httpx.AsyncClient(timeout=30.0) as client:
            ollama_resp = await client.post(
                f"{settings.ollama_base_url}/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                },
            )
            if ollama_resp.status_code == 200:
                data = ollama_resp.json()
                suggested = data.get("response", "").strip()
                if suggested:
                    # Save suggestion to conversation
                    conv.ai_suggested_reply = suggested
                    await db.commit()

                    return AIReplyResponse(
                        suggested_reply=suggested,
                        model_used=settings.ollama_model,
                    )
    except Exception:
        pass

    # Fallback: template-based reply
    fallback_reply = (
        "Thank you for your response. I'd love to schedule a brief call to discuss how we can help. "
        "Would you have 15 minutes available this week? I'm happy to work around your schedule."
    )

    conv.ai_suggested_reply = fallback_reply
    await db.commit()

    return AIReplyResponse(
        suggested_reply=fallback_reply,
        model_used="template-fallback",
    )
