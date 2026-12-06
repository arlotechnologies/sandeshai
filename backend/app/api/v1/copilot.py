"""AI Copilot API Endpoints."""

import asyncio
import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import CopilotMessage, CopilotSession, User
from app.services.copilot_actions import ActionTokenError, execute_confirmed_action
from app.services.copilot_service import CopilotService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/copilot", tags=["AI Copilot"])

AGENT_TIMEOUT_SECONDS = 75
HISTORY_MESSAGES = 16


class CopilotChatPayload(BaseModel):
    workspace_id: UUID
    prompt: str = Field(..., min_length=1, max_length=4000)
    session_id: Optional[UUID] = None
    entity_type: Optional[str] = None
    entity_id: Optional[str] = None


class CopilotConfirmPayload(BaseModel):
    workspace_id: UUID
    token: str = Field(..., min_length=10)


async def _get_owned_session(db: AsyncSession, session_id: UUID, workspace_id: UUID, user: User) -> CopilotSession:
    session = (await db.execute(
        select(CopilotSession).where(
            CopilotSession.id == session_id,
            CopilotSession.workspace_id == workspace_id,
            CopilotSession.user_id == user.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Copilot session not found")
    return session


@router.post("/chat")
async def process_copilot_chat(
    body: CopilotChatPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Run the Copilot agent on a prompt. Always answers: failures degrade to a friendly message."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)

    # 1. Retrieve (ownership-checked) or create the session, and load prior turns for context
    history: List[dict] = []
    if body.session_id:
        session = await _get_owned_session(db, body.session_id, body.workspace_id, user)
        prior = (await db.execute(
            select(CopilotMessage).where(CopilotMessage.session_id == session.id, CopilotMessage.role.in_(["user", "assistant"]))
            .order_by(CopilotMessage.created_at.desc()).limit(HISTORY_MESSAGES)
        )).scalars().all()
        history = [{"role": m.role, "content": m.content} for m in reversed(prior)]
    else:
        session = CopilotSession(workspace_id=body.workspace_id, user_id=user.id, title=body.prompt[:40])
        db.add(session)
        await db.flush()
    session_id = session.id

    # 2. Persist the user turn now, so a later rollback in the agent path can't lose it
    db.add(CopilotMessage(session_id=session_id, role="user", content=body.prompt))
    await db.commit()

    # 3. Answer, bounded in time and never raising to the client
    try:
        ai_resp = await asyncio.wait_for(
            CopilotService.process_user_query(
                db=db,
                workspace_id=body.workspace_id,
                prompt=body.prompt,
                entity_type=body.entity_type,
                entity_id=body.entity_id,
                user_id=user.id,
                history=history,
            ),
            timeout=AGENT_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        await db.rollback()
        ai_resp = {"role": "assistant", "content": "That took too long to answer. Try a narrower question, e.g. a specific campaign or lead.",
                   "tool_calls": [], "pending_actions": [], "mode": "timeout"}
    except Exception:
        logger.exception("[Copilot] chat failed")
        await db.rollback()
        ai_resp = {"role": "assistant", "content": "I hit a problem answering that. Please try again in a moment.",
                   "tool_calls": [], "pending_actions": [], "mode": "error"}

    # 4. Record the assistant turn (pending-action tokens are intentionally not stored)
    db.add(CopilotMessage(
        session_id=session_id, role="assistant", content=ai_resp["content"],
        tool_calls=ai_resp.get("tool_calls") or [],
    ))
    await db.commit()

    return {"session_id": str(session_id), "response": ai_resp}


@router.post("/actions/confirm")
async def confirm_copilot_action(
    body: CopilotConfirmPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Execute an action the Copilot proposed, after the user clicked Confirm."""
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
    try:
        result = await execute_confirmed_action(db, body.workspace_id, user.id, body.token)
    except ActionTokenError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except Exception:
        logger.exception("[Copilot] confirmed action failed")
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="The action could not be applied. Nothing was changed.")
    return {"status": "applied", "result": result}


@router.get("/sessions", response_model=List[dict])
async def list_copilot_sessions(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List recent Copilot chat sessions."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    res = await db.execute(
        select(CopilotSession).where(CopilotSession.workspace_id == workspace_id, CopilotSession.user_id == user.id)
        .order_by(CopilotSession.created_at.desc()).limit(20)
    )
    return [{"id": str(s.id), "title": s.title, "created_at": s.created_at.isoformat()} for s in res.scalars().all()]


@router.get("/sessions/{session_id}/messages", response_model=List[dict])
async def list_session_messages(
    session_id: UUID,
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Messages of one of the user's own sessions."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
    await _get_owned_session(db, session_id, workspace_id, user)
    res = await db.execute(select(CopilotMessage).where(CopilotMessage.session_id == session_id).order_by(CopilotMessage.created_at.asc()).limit(200))
    return [{"id": str(m.id), "role": m.role, "content": m.content, "tool_calls": m.tool_calls or [],
             "created_at": m.created_at.isoformat()} for m in res.scalars().all()]
