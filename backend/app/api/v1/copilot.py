"""AI Copilot API Endpoints."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import CopilotMessage, CopilotSession, User
from app.services.copilot_service import CopilotService

router = APIRouter(prefix="/copilot", tags=["AI Copilot"])


class CopilotChatPayload(BaseModel):
    workspace_id: UUID
    prompt: str
    session_id: Optional[UUID] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None


@router.post("/chat")
async def process_copilot_chat(
    body: CopilotChatPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Process user prompt with intent tool execution & Ollama response synthesis."""
    # 1. Retrieve or create session
    session_id = body.session_id
    if not session_id:
        session = CopilotSession(workspace_id=body.workspace_id, user_id=user.id, title=body.prompt[:40])
        db.add(session)
        await db.flush()
        session_id = session.id
    else:
        stmt = select(CopilotSession).where(CopilotSession.id == session_id)
        res = await db.execute(stmt)
        session = res.scalar_one_or_none()

    # 2. Record user message
    user_msg = CopilotMessage(session_id=session_id, role="user", content=body.prompt)
    db.add(user_msg)

    # 3. Process AI query
    ai_resp = await CopilotService.process_user_query(
        db=db,
        workspace_id=body.workspace_id,
        prompt=body.prompt,
        entity_type=body.entity_type,
        entity_id=body.entity_id,
    )

    # 4. Record assistant message
    asst_msg = CopilotMessage(
        session_id=session_id,
        role="assistant",
        content=ai_resp["content"],
        tool_calls=ai_resp["tool_calls"],
    )
    db.add(asst_msg)
    await db.commit()

    return {
        "session_id": str(session_id),
        "response": ai_resp,
    }


@router.get("/sessions", response_model=List[dict])
async def list_copilot_sessions(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List recent Copilot chat sessions."""
    stmt = select(CopilotSession).where(CopilotSession.workspace_id == workspace_id, CopilotSession.user_id == user.id).order_by(CopilotSession.created_at.desc()).limit(20)
    res = await db.execute(stmt)
    sessions = res.scalars().all()
    return [{"id": str(s.id), "title": s.title, "created_at": s.created_at.isoformat()} for s in sessions]
