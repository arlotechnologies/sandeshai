"""AI Email Analysis & Priority Engine Service — Analyzes sentiment, buying signals, urgency, summaries, and priority classifications."""

import json
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.models import EmailAnalysis, EmailMessage, Lead, Notification

logger = logging.getLogger(__name__)
settings = get_settings()


class EmailPriorityEngine:
    """Multi-factor classification engine combining headers, keywords, sender reputation, and AI reasoning."""

    PRIORITY_LEVELS = [
        "CRITICAL",
        "HIGH",
        "NEEDS_FOLLOWUP",
        "INTERESTED",
        "MEETING_REQUEST",
        "CUSTOMER_REPLY",
        "QUESTION",
        "WAITING_RESPONSE",
        "NEWSLETTER",
        "PROMOTION",
        "SOCIAL",
        "LOW",
        "SPAM",
    ]

    @classmethod
    def classify_fast_path(cls, subject: str, body: str, from_email: str, labels: List[str]) -> Optional[Dict[str, Any]]:
        """Fast rule-based classification to avoid burning AI credits on obvious newsletters/social/spam."""
        sub_lower = subject.lower()
        body_lower = body.lower()
        from_lower = from_email.lower()

        # 1. Automated Newsletters & Receipts
        if any(w in from_lower for w in ["noreply", "no-reply", "newsletter", "notifications", "updates", "mailer-daemon"]):
            if any(w in sub_lower for w in ["receipt", "invoice", "order confirmation", "statement", "digest", "weekly"]):
                return {
                    "intent": "TRANSACTIONAL",
                    "sentiment": "NEUTRAL",
                    "priority": "NEWSLETTER",
                    "urgency_score": 0.0,
                    "buying_signals": [],
                    "meeting_requested": False,
                    "followup_needed": False,
                    "objections": [],
                    "questions": [],
                    "unsubscribe_requested": False,
                    "positive_reply": False,
                    "negative_reply": False,
                    "short_summary": f"Automated notification/receipt from {from_email}",
                    "key_points": ["Automated sender", subject],
                    "requested_action": "No action required",
                    "recommended_response": "",
                    "confidence_score": 0.95,
                    "model_used": "rules-engine",
                }

        # 2. Unsubscribe request
        if any(p in body_lower or p in sub_lower for p in ["unsubscribe", "remove me", "please take me off", "stop emailing"]):
            return {
                "intent": "UNSUBSCRIBE",
                "sentiment": "NEGATIVE",
                "priority": "LOW",
                "urgency_score": 0.3,
                "buying_signals": [],
                "meeting_requested": False,
                "followup_needed": False,
                "objections": ["Requested unsubscribe"],
                "questions": [],
                "unsubscribe_requested": True,
                "positive_reply": False,
                "negative_reply": True,
                "short_summary": "Recipient requested to be unsubscribed from further communication.",
                "key_points": ["Unsubscribe requested"],
                "requested_action": "Add to suppression list",
                "recommended_response": "You have been removed from our list. Have a great day.",
                "confidence_score": 0.99,
                "model_used": "rules-engine",
            }

        return None


class EmailAnalysisService:
    """AI analysis pipeline using Groq LLaMA 3.3 70B (with fallback)."""

    ANALYSIS_PROMPT_TEMPLATE = """You are an expert enterprise sales intelligence AI. Analyze this inbound B2B email objectively based on actual content only. Do not hallucinate.

Sender: {from_name} <{from_email}>
Subject: {subject}
Content:
\"\"\"
{body}
\"\"\"

Respond with a strictly valid JSON object matching this schema:
{{
  "intent": "MEETING_REQUEST" | "PRICING_INQUIRY" | "OBJECTION" | "INTERESTED" | "GENERAL_QUESTION" | "NOT_INTERESTED" | "UNSUBSCRIBE" | "OTHER",
  "sentiment": "POSITIVE" | "NEGATIVE" | "NEUTRAL",
  "priority": "CRITICAL" | "HIGH" | "NEEDS_FOLLOWUP" | "INTERESTED" | "MEETING_REQUEST" | "CUSTOMER_REPLY" | "QUESTION" | "WAITING_RESPONSE" | "NEWSLETTER" | "PROMOTION" | "SOCIAL" | "LOW" | "SPAM",
  "urgency_score": 0.0 to 1.0,
  "buying_signals": ["string"],
  "meeting_requested": boolean,
  "followup_needed": boolean,
  "objections": ["string"],
  "questions": ["string"],
  "unsubscribe_requested": boolean,
  "positive_reply": boolean,
  "negative_reply": boolean,
  "short_summary": "1-2 sentence factual summary",
  "key_points": ["bullet 1", "bullet 2"],
  "requested_action": "Specific action requested by sender or required by sales team",
  "recommended_response": "Professional, concise proposed reply",
  "confidence_score": 0.0 to 1.0
}}

JSON OUTPUT ONLY:"""

    @classmethod
    async def analyze_email(cls, db: AsyncSession, email_message_id: UUID) -> Optional[EmailAnalysis]:
        """Analyze a single email message if not already analyzed."""
        # 1. Check if already analyzed (Caching to prevent burning credits)
        existing_stmt = select(EmailAnalysis).where(EmailAnalysis.email_message_id == email_message_id)
        existing_res = await db.execute(existing_stmt)
        existing_analysis = existing_res.scalar_one_or_none()
        if existing_analysis:
            return existing_analysis

        # 2. Fetch email message
        msg_stmt = select(EmailMessage).where(EmailMessage.id == email_message_id)
        msg_res = await db.execute(msg_stmt)
        msg = msg_res.scalar_one_or_none()
        if not msg:
            return None

        # 3. Check fast-path rules
        fast_result = EmailPriorityEngine.classify_fast_path(
            subject=msg.subject or "",
            body=msg.body_text or "",
            from_email=msg.from_email,
            labels=msg.labels or [],
        )

        analysis_dict = fast_result

        # 4. If not fast-path and Groq API Key configured, invoke Groq AI
        if not analysis_dict and settings.groq_api_key:
            analysis_dict = await cls._invoke_groq_analysis(
                from_name=msg.from_name or "",
                from_email=msg.from_email,
                subject=msg.subject or "",
                body=(msg.body_text or "")[:3000], # Cap to 3000 chars to avoid token exhaustion
            )

        # 5. Fallback heuristic analysis if no AI result
        if not analysis_dict:
            analysis_dict = cls._heuristic_fallback(msg.subject or "", msg.body_text or "", msg.from_email)

        # 6. Persist EmailAnalysis to database
        analysis = EmailAnalysis(
            workspace_id=msg.workspace_id,
            email_message_id=msg.id,
            intent=analysis_dict.get("intent", "GENERAL_INQUIRY"),
            sentiment=analysis_dict.get("sentiment", "NEUTRAL"),
            priority=analysis_dict.get("priority", "LOW"),
            urgency_score=float(analysis_dict.get("urgency_score", 0.0)),
            buying_signals=analysis_dict.get("buying_signals", []),
            meeting_requested=bool(analysis_dict.get("meeting_requested", False)),
            followup_needed=bool(analysis_dict.get("followup_needed", False)),
            objections=analysis_dict.get("objections", []),
            questions=analysis_dict.get("questions", []),
            unsubscribe_requested=bool(analysis_dict.get("unsubscribe_requested", False)),
            positive_reply=bool(analysis_dict.get("positive_reply", False)),
            negative_reply=bool(analysis_dict.get("negative_reply", False)),
            short_summary=analysis_dict.get("short_summary", ""),
            key_points=analysis_dict.get("key_points", []),
            requested_action=analysis_dict.get("requested_action", ""),
            recommended_response=analysis_dict.get("recommended_response", ""),
            confidence_score=float(analysis_dict.get("confidence_score", 0.8)),
            model_used=analysis_dict.get("model_used", settings.groq_model),
            analyzed_at=datetime.utcnow(),
        )
        db.add(analysis)

        # 7. Create real notifications for high-priority / meeting / positive signals
        if analysis.priority in ("CRITICAL", "HIGH", "MEETING_REQUEST", "INTERESTED") or analysis.meeting_requested:
            notif_type = "MEETING_REQUESTED" if analysis.meeting_requested else ("INTERESTED_REPLY" if analysis.positive_reply else "EMAIL_RECEIVED")
            notif_title = f"{'Meeting Request' if analysis.meeting_requested else 'High Priority Email'}: {msg.from_name or msg.from_email}"
            db.add(Notification(
                workspace_id=msg.workspace_id,
                type=notif_type,
                title=notif_title,
                message=analysis.short_summary or msg.subject,
                link=f"/inbox?thread={msg.id}",
                metadata_json={"email_id": str(msg.id), "priority": analysis.priority, "intent": analysis.intent},
            ))

        await db.commit()
        await db.refresh(analysis)
        await cls._publish_reply_events(db, msg, analysis)
        from app.services import reply_agent

        await reply_agent.handle_safely(db, msg.id)  # stop follow-ups, honour opt-outs, draft or send the reply
        return analysis

    @classmethod
    async def _publish_reply_events(cls, db: AsyncSession, msg: EmailMessage, analysis: EmailAnalysis) -> None:
        """Fire INTERESTED_REPLY / MEETING_REPLY automation triggers for a classified inbound email."""
        wants_meeting = bool(analysis.meeting_requested) or analysis.priority == "MEETING_REQUEST"
        interested = bool(analysis.positive_reply) or analysis.intent == "INTERESTED" or analysis.priority == "INTERESTED"
        if not (wants_meeting or interested):
            return
        from app.services.event_bus import EventBusService

        lead = None
        if msg.from_email:
            lead = (
                await db.execute(
                    select(Lead).where(Lead.workspace_id == msg.workspace_id, Lead.email == msg.from_email).limit(1)
                )
            ).scalar_one_or_none()
        payload = {
            "email_id": str(msg.id),
            "from_email": msg.from_email,
            "subject": msg.subject,
            "intent": analysis.intent,
            "priority": analysis.priority,
            "sentiment": analysis.sentiment,
            "summary": analysis.short_summary,
        }
        if lead:
            payload["lead_id"] = str(lead.id)
        for event_type, fires in (("MEETING_REPLY", wants_meeting), ("INTERESTED_REPLY", interested)):
            if fires:
                await EventBusService.publish_safely(
                    db=db,
                    workspace_id=msg.workspace_id,
                    event_type=event_type,
                    entity_type="LEAD" if lead else "EMAIL",
                    entity_id=lead.id if lead else msg.id,
                    payload=payload,
                    idempotency_key=f"{event_type}:{msg.id}",
                )

    @classmethod
    async def _invoke_groq_analysis(cls, from_name: str, from_email: str, subject: str, body: str) -> Optional[Dict[str, Any]]:
        """Call Groq Cloud LLaMA 3.3 70B API."""
        try:
            prompt = cls.ANALYSIS_PROMPT_TEMPLATE.format(
                from_name=from_name,
                from_email=from_email,
                subject=subject,
                body=body,
            )

            async with httpx.AsyncClient(timeout=settings.groq_timeout_seconds) as client:
                res = await client.post(
                    "https://api.groq.com/openai/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.groq_model,
                        "messages": [
                            {"role": "system", "content": "You are a specialized B2B sales email intelligence engine. Output valid JSON only."},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.1,
                        "response_format": {"type": "json_object"},
                    },
                )

                if res.status_code == 200:
                    data = res.json()
                    content = data["choices"][0]["message"]["content"]
                    parsed = json.loads(content)
                    parsed["model_used"] = settings.groq_model
                    return parsed
                else:
                    logger.warning(f"Groq API returned error {res.status_code}: {res.text}")
                    return None
        except Exception as e:
            logger.error(f"Groq API invocation failed: {e}")
            return None

    @classmethod
    def _heuristic_fallback(cls, subject: str, body: str, from_email: str) -> Dict[str, Any]:
        """High-accuracy heuristic fallback when no AI credits/network available."""
        sub_lower = subject.lower()
        body_lower = body.lower()

        is_meeting = any(k in body_lower or k in sub_lower for k in ["calendar", "zoom", "meet", "schedule", "call next week", "availability", "time to chat", "demo"])
        is_interested = any(k in body_lower or k in sub_lower for k in ["interested", "sounds good", "pricing", "send more info", "tell me more", "quote", "cost"])
        is_question = any(k in body_lower or k in sub_lower for k in ["how do you", "can you", "what is", "do you support", "?"])

        priority = "LOW"
        intent = "GENERAL_INQUIRY"
        sentiment = "NEUTRAL"
        urgency = 0.2

        if is_meeting:
            priority = "MEETING_REQUEST"
            intent = "MEETING_REQUEST"
            sentiment = "POSITIVE"
            urgency = 0.9
        elif is_interested:
            priority = "INTERESTED"
            intent = "INTERESTED"
            sentiment = "POSITIVE"
            urgency = 0.8
        elif is_question:
            priority = "QUESTION"
            intent = "GENERAL_QUESTION"
            sentiment = "NEUTRAL"
            urgency = 0.6

        return {
            "intent": intent,
            "sentiment": sentiment,
            "priority": priority,
            "urgency_score": urgency,
            "buying_signals": ["Keyword matching: positive buying intent detected"] if is_interested else [],
            "meeting_requested": is_meeting,
            "followup_needed": is_meeting or is_question or is_interested,
            "objections": [],
            "questions": [subject] if is_question else [],
            "unsubscribe_requested": False,
            "positive_reply": is_meeting or is_interested,
            "negative_reply": False,
            "short_summary": f"Inbound inquiry from {from_email}: {subject}",
            "key_points": [subject, f"Urgency: {int(urgency * 100)}%"],
            "requested_action": "Reply to prospect" if (is_meeting or is_interested) else "Review email",
            "recommended_response": "Hi, thanks for reaching out. Let me share the details with you or schedule a quick call.",
            "confidence_score": 0.75,
            "model_used": "heuristic-engine",
        }

    @classmethod
    async def batch_analyze_unprocessed(cls, db: AsyncSession, limit: int = 10) -> int:
        """Batch process emails that don't have an EmailAnalysis record yet."""
        # Find EmailMessages without EmailAnalysis
        stmt = (
            select(EmailMessage.id)
            .outerjoin(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
            .where(EmailAnalysis.id == None)
            .limit(limit)
        )
        res = await db.execute(stmt)
        msg_ids = res.scalars().all()

        analyzed_count = 0
        for msg_id in msg_ids:
            analysis = await cls.analyze_email(db, msg_id)
            if analysis:
                analyzed_count += 1

        return analyzed_count
