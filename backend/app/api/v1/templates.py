"""Email Template Catalog & AI Template Generator Endpoints."""

import json
import logging
import re
from typing import Any, Dict, List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.provider import AIProviderFactory
from app.database import get_db
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
from app.models.models import EmailTemplate, User

logger = logging.getLogger(__name__)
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


class UpdateTemplatePayload(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None
    tone: Optional[str] = None


class PreviewTemplatePayload(BaseModel):
    variables: Dict[str, Any] = {}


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
        await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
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
    await verify_workspace_access(workspace_id=body.workspace_id, user=user, db=db)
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
    """Generate AI email template using Groq (with deterministic fallback if AI unavailable)."""
    tone = body.tone or "Professional"
    provider = AIProviderFactory.get_provider()
    if provider.is_configured():
        prompt = (
            "Write a high-converting B2B cold outreach email template using placeholders "
            "{{first_name}} and {{company}}.\n"
            f"Objective: {body.objective}\nAudience: {body.audience}\nTone: {tone}\n"
            'Return strict JSON: {"subject": "...", "body": "...", "recommended_category": "...", "recommended_tone": "..."}'
        )
        try:
            raw = await provider.generate_text(prompt=prompt, system_prompt="You are a B2B copywriting expert. Respond only with valid JSON.")
            cleaned = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(cleaned)
            if data.get("subject") and data.get("body"):
                return {
                    "subject": data["subject"],
                    "body": data["body"],
                    "recommended_category": data.get("recommended_category", "Cold Outreach"),
                    "recommended_tone": data.get("recommended_tone", tone),
                    "provider": "groq",
                }
        except Exception as exc:
            logger.warning(f"Groq template generation fallback: {exc}")

    subject = f"Idea for {{{{company}}}}: {body.objective[:48]}"
    body_text = (
        f"Hi {{{{first_name}}}},\n\n"
        f"I reached out because we help {body.audience} achieve {body.objective}.\n\n"
        f"Would you be open to a quick 5-minute conversation to explore how this fits into {{{{company}}}}'s goals?\n\n"
        "Best regards,\nYour Name"
    )
    return {
        "subject": subject,
        "body": body_text,
        "recommended_category": "Cold Outreach",
        "recommended_tone": tone,
        "provider": "fallback",
    }


@router.get("/{template_id}", response_model=dict)
async def get_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    tmpl = (await db.execute(select(EmailTemplate).where(EmailTemplate.id == template_id))).scalar_one_or_none()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template not found")
    if not tmpl.is_system and tmpl.workspace_id:
        await verify_workspace_access(workspace_id=tmpl.workspace_id, user=user, db=db)
    return {
        "id": str(tmpl.id),
        "name": tmpl.name,
        "category": tmpl.category,
        "subject": tmpl.subject,
        "body": tmpl.body,
        "tone": tmpl.tone,
        "is_system": tmpl.is_system,
    }


@router.patch("/{template_id}", response_model=dict)
async def update_template(
    template_id: UUID,
    body: UpdateTemplatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    tmpl = (await db.execute(select(EmailTemplate).where(EmailTemplate.id == template_id))).scalar_one_or_none()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template not found")
    if tmpl.is_system:
        raise HTTPException(status_code=403, detail="System templates cannot be modified.")
    if tmpl.workspace_id:
        await verify_workspace_access(workspace_id=tmpl.workspace_id, user=user, db=db)
    for field in ("name", "category", "subject", "body", "tone"):
        val = getattr(body, field)
        if val is not None:
            setattr(tmpl, field, val)
    await db.commit()
    await db.refresh(tmpl)
    return {"id": str(tmpl.id), "name": tmpl.name, "subject": tmpl.subject, "body": tmpl.body, "category": tmpl.category, "tone": tmpl.tone}


@router.delete("/{template_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_template(
    template_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    tmpl = (await db.execute(select(EmailTemplate).where(EmailTemplate.id == template_id))).scalar_one_or_none()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template not found")
    if tmpl.is_system:
        raise HTTPException(status_code=403, detail="System templates cannot be deleted.")
    if tmpl.workspace_id:
        await verify_workspace_access(workspace_id=tmpl.workspace_id, user=user, db=db)
    await db.delete(tmpl)
    await db.commit()


@router.post("/{template_id}/preview", response_model=dict)
async def preview_template(
    template_id: UUID,
    body: PreviewTemplatePayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    tmpl = (await db.execute(select(EmailTemplate).where(EmailTemplate.id == template_id))).scalar_one_or_none()
    if not tmpl:
        raise HTTPException(status_code=404, detail="Template not found")
    if not tmpl.is_system and tmpl.workspace_id:
        await verify_workspace_access(workspace_id=tmpl.workspace_id, user=user, db=db)

    def _sub(text: str) -> str:
        return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", lambda m: str(body.variables.get(m.group(1), m.group(0))), text or "")

    return {"subject": _sub(tmpl.subject), "body": _sub(tmpl.body)}
