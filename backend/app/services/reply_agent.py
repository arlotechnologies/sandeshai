"""AI reply agent: reads an analysed inbound email, stops follow-ups, and drafts (or sends) a reply.

Safety model, in priority order:
  1. Never answer machines (bounces, no-reply, auto-responders) and never reply to opt-outs or "not interested".
  2. Facts come only from the workspace's own `company_context`; anything the model can't ground there goes to a human.
  3. AUTO mode sends only safe intents, above the confidence threshold, under a daily cap, and never twice in a loop.
     Template fallbacks (AI unavailable) are never auto-sent.
  Every decision is stored as a ReplyDraft, so nothing the agent does is invisible.
"""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    AgentPolicy, CampaignLead, Email, EmailAnalysis, EmailMessage, EmailStatus, Lead, LeadStatus, Mailbox, ReplyDraft,
    SuppressionList, WorkspaceOutreachSettings,
)
from app.services.bounce_parser import looks_like_bounce

logger = logging.getLogger(__name__)

AGENT_REPLY_PRIORITY = 5
LOOP_WINDOW = timedelta(hours=24)
MAX_REPLIES_PER_RECIPIENT = 2
_NOREPLY_RE = re.compile(r"(^|[._\-+])(no-?reply|do-?not-?reply|donotreply|mailer-daemon|postmaster|bounces?|notifications?)([._\-+@]|$)", re.I)
_OOO_RE = re.compile(r"out of (the )?office|automatic reply|auto-?reply|autoreply|away from (my )?(desk|email)|on (annual )?leave|vacation responder", re.I)
_QUOTE_RE = re.compile(r"(?m)^(>.*|On .{5,120}wrote:.*|-{2,}\s*Original Message\s*-{2,}.*|From:\s.+Sent:\s.+)$", re.S)
_ACTIVE_CAMPAIGN_STATUSES = ["PENDING", "QUEUED", "ACTIVE", "WAITING", "PAUSED"]


class DraftOut(BaseModel):
    body: str = Field(..., description="Plain-text reply body, no subject line")
    confidence: float = Field(0.5, ge=0.0, le=1.0, description="How sure you are the reply is correct and fully grounded in the context")
    needs_human: bool = Field(False, description="True if the question can't be answered from the context or is sensitive")
    reason: str = Field("", description="Short reason when needs_human is true")


DraftFn = Callable[[Dict[str, Any]], Awaitable[Dict[str, Any]]]


@dataclass
class PolicyView:
    mode: str = "APPROVAL"
    auto_intents: tuple = ("MEETING_REQUEST", "GENERAL_QUESTION", "INTERESTED")
    min_confidence: float = 0.8
    max_auto_per_day: int = 50
    escalate_keywords: tuple = ("pricing", "price", "contract", "legal", "lawyer", "refund", "cancel", "complaint", "gdpr", "discount")
    company_context: str = ""
    tone: str = "professional, warm and concise"


def strip_quoted(text: str) -> str:
    """The new part of a reply, without the quoted history below it."""
    m = _QUOTE_RE.search(text or "")
    return (text[: m.start()] if m else (text or "")).strip()


async def load_policy(db: AsyncSession, workspace_id) -> PolicyView:
    p = (await db.execute(select(AgentPolicy).where(AgentPolicy.workspace_id == workspace_id))).scalar_one_or_none()
    if not p:
        return PolicyView()  # default: draft for human approval, never send on its own
    return PolicyView(p.mode, tuple(p.auto_intents or ()), p.min_confidence, p.max_auto_per_day,
                      tuple(k.lower() for k in (p.always_escalate_keywords or ())), p.company_context or "", p.tone or "professional")


# --------------------------------------------------------------------------- the model call
async def llm_draft(ctx: Dict[str, Any]) -> Dict[str, Any]:
    from app.ai.provider import AIProviderFactory

    provider = AIProviderFactory.get_provider()
    system = (
        "You write email replies for a B2B sales team. Rules: (1) Use ONLY facts in COMPANY CONTEXT; never invent prices, dates, "
        "features, customers or commitments. (2) If the sender's question can't be answered from the context, or is about pricing, "
        "contracts, legal or complaints, set needs_human=true and write a short holding reply. (3) Be brief, specific and friendly, "
        f"tone: {ctx['tone']}. (4) Plain text only. No subject line, no placeholders like [Name]. (5) Do not repeat the quoted history."
    )
    thread = "\n---\n".join(ctx["thread"]) or "(no earlier messages)"
    prompt = (
        f"COMPANY CONTEXT:\n{ctx['company_context'] or '(none provided)'}\n\n"
        f"EARLIER IN THREAD (oldest first):\n{thread}\n\n"
        f"INBOUND MESSAGE from {ctx['from_name']} <{ctx['from_email']}>, subject \"{ctx['subject']}\":\n{ctx['body']}\n\n"
        f"ANALYSIS: intent={ctx['intent']}, sentiment={ctx['sentiment']}, questions={ctx['questions']}, requested_action={ctx['requested_action']}\n"
        f"Sign off as: {ctx['sender_name']}"
    )
    out = await provider.generate_json(prompt, DraftOut, system_prompt=system)
    return {**out.model_dump(), "model": provider.default_model}


# --------------------------------------------------------------------------- helpers
async def _thread_context(db: AsyncSession, msg: EmailMessage, limit: int = 4) -> List[str]:
    if not msg.thread_id:
        return []
    rows = (await db.execute(select(EmailMessage).where(
        EmailMessage.workspace_id == msg.workspace_id, EmailMessage.thread_id == msg.thread_id, EmailMessage.id != msg.id,
        EmailMessage.message_date <= msg.message_date).order_by(EmailMessage.message_date.desc()).limit(limit))).scalars().all()
    return [f"{'WE' if r.is_sent else r.from_email} wrote: {strip_quoted(r.body_text or '')[:600]}" for r in reversed(rows)]


async def _stop_sequences(db: AsyncSession, workspace_id, lead_id, reason: str, status: str = "REPLIED") -> int:
    """A prospect who replied must stop receiving automated follow-ups."""
    res = await db.execute(update(CampaignLead).where(
        CampaignLead.workspace_id == workspace_id, CampaignLead.lead_id == lead_id, CampaignLead.status.in_(_ACTIVE_CAMPAIGN_STATUSES))
        .values(status=status, stop_reason=reason, stopped_at=datetime.utcnow()).execution_options(synchronize_session=False))
    return res.rowcount or 0


def _is_machine(msg: EmailMessage) -> Optional[str]:
    if msg.is_auto_reply:
        return "Automatic message (Auto-Submitted / bulk headers)"
    if _NOREPLY_RE.search(msg.from_email or ""):
        return "Sender is a no-reply or system address"
    if looks_like_bounce(msg.from_email, msg.subject or ""):
        return "Bounce notice"
    if _OOO_RE.search(msg.subject or "") or _OOO_RE.search((msg.body_text or "")[:400]):
        return "Out-of-office / auto-responder"
    return None


async def _skip(db, msg, reason: str, lead_id=None, intent=None) -> ReplyDraft:
    d = ReplyDraft(workspace_id=msg.workspace_id, email_message_id=msg.id, lead_id=lead_id, mailbox_id=msg.mailbox_id,
                   to_email=msg.reply_to or msg.from_email or "", subject="", body="", intent=intent, status="SKIPPED", reason=reason)
    db.add(d)
    await db.commit()
    return d


# --------------------------------------------------------------------------- main entry
async def process_inbound(db: AsyncSession, email_message_id: UUID, session_factory=None, draft_fn: Optional[DraftFn] = None,
                          send_fn=None) -> Optional[ReplyDraft]:
    """Handle one analysed inbound message. Idempotent: at most one ReplyDraft per message."""
    msg = (await db.execute(select(EmailMessage).where(EmailMessage.id == email_message_id))).scalar_one_or_none()
    if msg is None or msg.is_sent or msg.is_spam or (msg.folder or "INBOX").upper() not in ("INBOX", "PRIMARY"):
        return None
    if (await db.execute(select(ReplyDraft.id).where(ReplyDraft.email_message_id == msg.id))).first():
        return None
    analysis = (await db.execute(select(EmailAnalysis).where(EmailAnalysis.email_message_id == msg.id))).scalar_one_or_none()
    if analysis is None:
        return None
    policy = await load_policy(db, msg.workspace_id)

    machine = _is_machine(msg)
    if machine:
        return await _skip(db, msg, machine, intent=analysis.intent) if policy.mode != "OFF" else None

    lead = (await db.execute(select(Lead).where(Lead.workspace_id == msg.workspace_id, func.lower(Lead.email) == (msg.from_email or "").lower()).limit(1))).scalar_one_or_none()
    lead_id = lead.id if lead else None
    wants_out = analysis.unsubscribe_requested or analysis.intent == "UNSUBSCRIBE"
    not_interested = analysis.intent == "NOT_INTERESTED" or (analysis.negative_reply and not analysis.questions)

    # Side effects that never depend on the agent mode: honour opt-outs, stop sequences once someone replies.
    if wants_out:
        if not (await db.execute(select(SuppressionList.id).where(SuppressionList.workspace_id == msg.workspace_id, SuppressionList.email == msg.from_email.lower()))).first():
            db.add(SuppressionList(workspace_id=msg.workspace_id, email=msg.from_email.lower(), reason="UNSUBSCRIBED", source="REPLY_AGENT"))
        if lead:
            lead.status = LeadStatus.UNSUBSCRIBED
            await _stop_sequences(db, msg.workspace_id, lead.id, "Replied asking to unsubscribe", "SUPPRESSED")
        return await _skip(db, msg, "Recipient asked to unsubscribe: suppressed, no reply sent", lead_id, analysis.intent)
    if lead:
        if not_interested:
            lead.status = LeadStatus.NOT_INTERESTED
        elif analysis.meeting_requested or analysis.positive_reply or analysis.intent in ("INTERESTED", "MEETING_REQUEST"):
            lead.status = LeadStatus.INTERESTED
        elif lead.status in (LeadStatus.NEW, LeadStatus.QUALIFIED, LeadStatus.CONTACTED):
            lead.status = LeadStatus.REPLIED
        await _stop_sequences(db, msg.workspace_id, lead.id, "Prospect replied")
    if not_interested:
        return await _skip(db, msg, "Prospect is not interested: lead updated, no reply sent", lead_id, analysis.intent)
    if policy.mode == "OFF":
        await db.commit()
        return None

    to_email = (msg.reply_to or msg.from_email or "").strip()
    if (await db.execute(select(SuppressionList.id).where(SuppressionList.workspace_id == msg.workspace_id, SuppressionList.email == to_email.lower()))).first():
        return await _skip(db, msg, "Recipient is on the suppression list", lead_id, analysis.intent)

    # ---- draft
    ws_settings = (await db.execute(select(WorkspaceOutreachSettings).where(WorkspaceOutreachSettings.workspace_id == msg.workspace_id))).scalar_one_or_none()
    mailbox = (await db.execute(select(Mailbox).where(Mailbox.id == msg.mailbox_id))).scalar_one_or_none()
    sender_name = (ws_settings.sender_name if ws_settings and ws_settings.sender_name else None) or (mailbox.from_name if mailbox else None) or "The team"
    inbound_text = strip_quoted(msg.body_text or "")[:3000]
    ctx = {"tone": policy.tone, "company_context": policy.company_context, "thread": await _thread_context(db, msg), "from_name": msg.from_name or "",
           "from_email": msg.from_email, "subject": msg.subject or "", "body": inbound_text, "intent": analysis.intent, "sentiment": analysis.sentiment,
           "questions": analysis.questions or [], "requested_action": analysis.requested_action or "", "sender_name": sender_name}
    try:
        out = await (draft_fn or llm_draft)(ctx)
        body, confidence, needs_human, why, generated_by = out["body"].strip(), float(out.get("confidence", 0.5)), bool(out.get("needs_human")), out.get("reason", ""), out.get("model", "ai")
        if not body:
            raise ValueError("empty draft")
    except Exception as exc:
        logger.warning(f"[ReplyAgent] AI draft unavailable ({type(exc).__name__}); using template for human review")
        body = (analysis.recommended_response or "Thanks for your message. We'll get back to you shortly.").strip()
        confidence, needs_human, why, generated_by = 0.5, True, "AI unavailable: template draft needs review", "template"
    if ws_settings and ws_settings.default_signature and ws_settings.default_signature.strip() not in body:
        body = f"{body}\n\n{ws_settings.default_signature.strip()}"
    subject = msg.subject if (msg.subject or "").lower().startswith("re:") else f"Re: {msg.subject or ''}".strip()

    # ---- decide: auto-send only when every safety check passes
    reasons: List[str] = []
    if policy.mode != "AUTO":
        reasons.append("Approval mode: a person sends this reply")
    else:
        text = f"{msg.subject} {inbound_text}".lower()
        hit = [k for k in policy.escalate_keywords if k and k in text]
        if hit:
            reasons.append(f"Sensitive topic ({', '.join(hit[:3])})")
        if analysis.intent not in policy.auto_intents:
            reasons.append(f"Intent {analysis.intent} is not approved for auto-reply")
        if analysis.priority == "CRITICAL" or analysis.sentiment == "NEGATIVE":
            reasons.append("Critical or negative message")
        if needs_human:
            reasons.append(why or "Model asked for human review")
        if confidence < policy.min_confidence:
            reasons.append(f"Confidence {confidence:.2f} below {policy.min_confidence:.2f}")
        if generated_by == "template":
            reasons.append("Template drafts are never auto-sent")
        since = datetime.utcnow() - LOOP_WINDOW
        if (await db.execute(select(func.count(ReplyDraft.id)).where(ReplyDraft.workspace_id == msg.workspace_id, ReplyDraft.auto_sent.is_(True), ReplyDraft.decided_at >= since))).scalar() >= policy.max_auto_per_day:
            reasons.append("Daily auto-reply limit reached")
        if (await db.execute(select(func.count(ReplyDraft.id)).where(ReplyDraft.workspace_id == msg.workspace_id, func.lower(ReplyDraft.to_email) == to_email.lower(),
                                                                       ReplyDraft.status == "SENT", ReplyDraft.decided_at >= since))).scalar() >= MAX_REPLIES_PER_RECIPIENT:
            reasons.append("Already replied to this person twice today (possible loop)")
        if ws_settings and ws_settings.emergency_paused:
            reasons.append("Workspace outreach is paused")
        if mailbox is None or not mailbox.is_active:
            reasons.append("Sending mailbox unavailable")

    draft = ReplyDraft(workspace_id=msg.workspace_id, email_message_id=msg.id, lead_id=lead_id, mailbox_id=msg.mailbox_id, to_email=to_email, subject=subject,
                       body=body, intent=analysis.intent, confidence=confidence, generated_by=generated_by, status="PENDING_APPROVAL",
                       reason="; ".join(reasons) or None)
    db.add(draft)
    await db.commit()

    if policy.mode == "AUTO" and not reasons:
        await send_draft(db, draft, auto=True, session_factory=session_factory, send_fn=send_fn)
    return draft


async def send_draft(db: AsyncSession, draft: ReplyDraft, user_id=None, body: Optional[str] = None, subject: Optional[str] = None,
                     auto: bool = False, session_factory=None, send_fn=None) -> ReplyDraft:
    """Queue the reply through the normal send pipeline (threaded, rate-limited, retried) and deliver it right away."""
    from app.database import async_session
    from app.services import bulk_sender
    from app.services import send_providers as sp

    if draft.status not in ("PENDING_APPROVAL", "FAILED"):
        raise ValueError(f"Draft is {draft.status}; only pending drafts can be sent")
    msg = (await db.execute(select(EmailMessage).where(EmailMessage.id == draft.email_message_id))).scalar_one()
    mailbox = (await db.execute(select(Mailbox).where(Mailbox.id == msg.mailbox_id))).scalar_one_or_none()
    if mailbox is None:
        draft.status, draft.reason = "FAILED", "Sending mailbox no longer exists"
        await db.commit()
        return draft
    if (await db.execute(select(SuppressionList.id).where(SuppressionList.workspace_id == draft.workspace_id, SuppressionList.email == draft.to_email.lower()))).first():
        draft.status, draft.reason = "SKIPPED", "Recipient was suppressed before sending"
        await db.commit()
        return draft

    if body is not None:
        draft.body = body
    if subject is not None:
        draft.subject = subject
    now = datetime.utcnow()
    email = Email(workspace_id=draft.workspace_id, lead_id=draft.lead_id, mailbox_id=mailbox.id, to_email=draft.to_email, from_email=mailbox.email,
                  from_name=mailbox.from_name, subject=draft.subject, body=draft.body, category="agent_reply", priority=AGENT_REPLY_PRIORITY,
                  status=EmailStatus.QUEUED, scheduled_at=now, queued_at=now, in_reply_to=msg.message_id_header,
                  references=" ".join(x for x in [msg.thread_id if (msg.thread_id or "").startswith("<") else None, msg.message_id_header] if x) or None,
                  idempotency_key=f"agent-reply:{draft.id}")
    db.add(email)
    db.add(EmailMessage(workspace_id=draft.workspace_id, mailbox_id=mailbox.id, provider_message_id=f"agent:{draft.id}", thread_id=msg.thread_id or msg.provider_message_id,
                        from_email=mailbox.email, from_name=mailbox.from_name, to_emails=[draft.to_email], subject=draft.subject, body_text=draft.body,
                        folder="SENT", labels=["SENT"], is_read=True, is_sent=True, message_date=now))
    msg.is_read = True
    draft.status, draft.auto_sent, draft.decided_by, draft.decided_at = "SENT", auto, user_id, now
    await db.flush()
    draft.sent_email_id = email.id
    await db.commit()

    await bulk_sender.send_now(session_factory or async_session, [email.id], send_fn=send_fn or sp.send_chunk)
    return draft


async def handle_safely(db: AsyncSession, email_message_id: UUID) -> None:
    """Hook for the analysis pipeline: the agent must never break inbound processing."""
    try:
        await process_inbound(db, email_message_id)
    except Exception:
        logger.exception("[ReplyAgent] failed for message %s", email_message_id)
        try:
            await db.rollback()
        except Exception:
            pass
