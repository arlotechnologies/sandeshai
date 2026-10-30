"""Lead Notes API routes — Phase 2 implementation."""

from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import Lead, LeadActivity, LeadNote, User
from app.schemas.schemas import LeadNoteCreate, LeadNoteResponse, LeadNoteUpdate

router = APIRouter(prefix="/leads", tags=["Lead Notes"])


def build_note_response(note: LeadNote) -> dict:
    res = LeadNoteResponse.model_validate(note).model_dump()
    if note.author:
        res["author_name"] = note.author.name or note.author.email
    return res


@router.get("/{id}/notes", response_model=List[LeadNoteResponse])
async def list_lead_notes(
    id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """List all notes for a specific lead."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    # Verify lead exists in workspace
    lead_stmt = select(Lead).where(Lead.id == id, Lead.workspace_id == workspace_id)
    lead_res = await db.execute(lead_stmt)
    if not lead_res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found in specified workspace.",
        )

    stmt = (
        select(LeadNote)
        .options(selectinload(LeadNote.author))
        .where(LeadNote.lead_id == id, LeadNote.workspace_id == workspace_id)
        .order_by(LeadNote.created_at.desc())
    )
    res = await db.execute(stmt)
    notes = res.scalars().all()

    return [build_note_response(n) for n in notes]


@router.post("/{id}/notes", response_model=LeadNoteResponse)
async def create_lead_note(
    id: UUID,
    body: LeadNoteCreate,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Add a new note to lead and record activity."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    lead_stmt = select(Lead).where(Lead.id == id, Lead.workspace_id == workspace_id)
    lead_res = await db.execute(lead_stmt)
    lead = lead_res.scalar_one_or_none()
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lead not found in specified workspace.",
        )

    note = LeadNote(
        workspace_id=workspace_id,
        lead_id=id,
        author_user_id=user.id,
        content=body.content.strip(),
    )
    db.add(note)
    await db.flush()

    # Update notes_summary on lead for quick access
    lead.notes_summary = body.content.strip()[:200]

    # Activity log
    act = LeadActivity(
        workspace_id=workspace_id,
        lead_id=id,
        actor_user_id=user.id,
        type="NOTE_ADDED",
        description=f"Note added by {user.name or user.email}: {body.content[:60]}...",
    )
    db.add(act)

    await db.commit()
    await db.refresh(note)

    reloaded_stmt = (
        select(LeadNote)
        .options(selectinload(LeadNote.author))
        .where(LeadNote.id == note.id)
    )
    reloaded_res = await db.execute(reloaded_stmt)
    reloaded_note = reloaded_res.scalar_one()

    return build_note_response(reloaded_note)


@router.patch("/{id}/notes/{note_id}", response_model=LeadNoteResponse)
async def update_lead_note(
    id: UUID,
    note_id: UUID,
    body: LeadNoteUpdate,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Edit existing note."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = (
        select(LeadNote)
        .options(selectinload(LeadNote.author))
        .where(
            LeadNote.id == note_id,
            LeadNote.lead_id == id,
            LeadNote.workspace_id == workspace_id,
        )
    )
    res = await db.execute(stmt)
    note = res.scalar_one_or_none()

    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found for this lead.",
        )

    if note.author_user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only edit your own notes.",
        )

    note.content = body.content.strip()
    await db.commit()
    await db.refresh(note)

    return build_note_response(note)


@router.delete("/{id}/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_lead_note(
    id: UUID,
    note_id: UUID,
    workspace_id: UUID = Query(...),
    user: User = Depends(get_current_user_from_header),
    db: AsyncSession = Depends(get_db),
):
    """Delete a lead note."""
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)

    stmt = select(LeadNote).where(
        LeadNote.id == note_id,
        LeadNote.lead_id == id,
        LeadNote.workspace_id == workspace_id,
    )
    res = await db.execute(stmt)
    note = res.scalar_one_or_none()

    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found for this lead.",
        )

    await db.delete(note)
    await db.commit()
