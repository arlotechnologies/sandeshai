"""Email Template Catalog & AI Template Generator Endpoints."""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header
from app.models.models import EmailTemplate, User

router = APIRouter(prefix="/templates", tags=["Email Templates"])


class CreateTemplatePayload(BaseModel):
    workspace_id: UUID
    name: str
    category: Optional[str] = "Cold Outreach"
    subject: str
    body: str
    tone: Optional[str] = "Professional"


class GenerateAiTemplatePayload(BaseModel):
    objective: str
    audience: str
    tone: Optional[str] = "Professional"


async def seed_system_templates_if_empty(db: AsyncSession):
    """Seed initial high-performing system email templates."""
    stmt = select(EmailTemplate).where(EmailTemplate.is_system.is_(True))
    res = await db.execute(stmt)
    if res.scalars().all():
        return

    defaults = [
        {
            "name": "Problem Agitation Intro",
            "category": "Cold Outreach",
            "subject": "Quick question about {{company}}'s outreach speed",
            "body": "Hi {{first_name}},\n\nNoticed {{company}} is expanding sales outreach. Most founders struggle with low reply rates due to generic copy.\n\nWe built an AI platform that personalizes cold outreach in seconds.\n\nWorth a 5-minute chat this Tuesday?\n\nBest,\nYour Name",
            "tone": "Direct",
            "is_system": True,
        },
        {
            "name": "Value Proposition Follow-up",
            "category": "Follow-up",
            "subject": "Re: Quick question about {{company}}'s outreach speed",
            "body": "Hi {{first_name}},\n\nFollowing up on my previous note. Thought you might find our latest B2B case study relevant—our client boosted positive replies by 34%.\n\nShould I send over the 1-page summary?\n\nBest,\nYour Name",
            "tone": "Consultative",
            "is_system": True,
        },
    ]

    for d in defaults:
        db.add(EmailTemplate(**d))
    await db.commit()


@router.get("", response_model=List[dict])
async def list_templates(
    workspace_id: Optional[UUID] = Query(None),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """List system templates and workspace-custom templates."""
    await seed_system_templates_if_empty(db)

    conditions = [EmailTemplate.is_system.is_(True)]
    if workspace_id:
        conditions.append(EmailTemplate.workspace_id == workspace_id)

    stmt = select(EmailTemplate).where(or_(*conditions)).order_by(EmailTemplate.created_at.desc())
    res = await db.execute(stmt)
    templates = res.scalars().all()

    return [
        {
            "id": str(t.id),
            "name": t.name,
            "category": t.category,
            "subject": t.subject,
            "body": t.body,
            "tone": t.tone,
            "is_system": t.is_system,
        }
        for t in templates
    ]


@router.post("", response_model=dict)
async def create_template(
    body: CreateTemplatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Create custom workspace email template."""
    tmpl = EmailTemplate(
        workspace_id=body.workspace_id,
        name=body.name,
        category=body.category or "Cold Outreach",
        subject=body.subject,
        body=body.body,
        tone=body.tone or "Professional",
        is_system=False,
        created_by=user.id,
    )
    db.add(tmpl)
    await db.commit()
    await db.refresh(tmpl)
    return {"id": str(tmpl.id), "name": tmpl.name}


@router.post("/generate-ai")
async def generate_ai_template(
    body: GenerateAiTemplatePayload,
    user: User = Depends(get_current_user_from_header),
):
    """Generate AI email template based on target objective and audience."""
    subject = f"Idea for {body.audience}: {body.objective[:30]}"
    body_text = f"Hi {{{{first_name}}}},\n\nI reached out because we help {body.audience} achieve {body.objective}.\n\nWould you be open to a quick 5-minute conversation to explore how this fits into {{{{company}}}}'s goals?\n\nBest regards,\nYour Name"
    return {
        "subject": subject,
        "body": body_text,
        "recommended_category": "Cold Outreach",
        "recommended_tone": body.tone or "Professional",
    }
