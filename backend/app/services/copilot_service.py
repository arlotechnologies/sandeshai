"""AI Copilot Engine with Secure Intent Classification, Tool Dispatching & Groq Synthesis."""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.ai.providers.groq import GroqProvider
from app.models.models import Campaign, Company, Deal, EmailAnalysis, EmailMessage, Lead, Workspace

logger = logging.getLogger(__name__)

# List of Forbidden High-Risk Operations
FORBIDDEN_KEYWORDS = [
    "delete all", "drop table", "smtp password", "api key", "secret",
    "stripe_secret", "launch campaign", "change billing", "invite user", "export database"
]


class CopilotService:
    """Product-Wide AI Assistant Engine with Tenant Isolation & Live Workspace Grounding."""

    @staticmethod
    async def process_user_query(
        db: AsyncSession,
        workspace_id: UUID,
        prompt: str,
        entity_type: Optional[str] = None,
        entity_id: Optional[str] = None,
        user_id: Optional[UUID] = None,
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        """Answer a Copilot question.

        Uses the tool-calling agent when Groq is configured; falls back to the deterministic
        keyword router if it is not, or if the agent errors out.
        """
        lowered = prompt.lower().strip()

        # Security guard against secret lookups & unsafe bulk actions (applies to both paths)
        for forbidden in FORBIDDEN_KEYWORDS:
            if forbidden in lowered:
                return {
                    "role": "assistant",
                    "content": f"Security Notice: Action containing '{forbidden}' is restricted. High-risk operations (credential lookups, bulk deletions, billing edits) cannot be executed autonomously.",
                    "tool_calls": [],
                    "pending_actions": [],
                }

        provider = GroqProvider()
        if provider.is_configured() and user_id:
            try:
                from app.services.copilot_agent import run_agent

                # The agent may touch the session; isolate so a failure can't poison the fallback path.
                return await run_agent(db, provider, workspace_id, user_id, prompt, history)
            except Exception as exc:
                logger.warning(f"[Copilot] Agent failed ({exc}); using deterministic fallback.")
                await db.rollback()

        resp = await CopilotService._deterministic_answer(db, workspace_id, prompt, lowered, provider)
        resp.setdefault("pending_actions", [])
        resp["mode"] = "fallback"
        return resp

    @staticmethod
    async def _deterministic_answer(
        db: AsyncSession,
        workspace_id: UUID,
        prompt: str,
        lowered: str,
        provider: "GroqProvider",
    ) -> Dict[str, Any]:
        """Keyword-routed answers used when the AI agent is unavailable."""

        tool_used = "workspace_summary"
        result_data: Any = None

        # 2. Intent-Based Authorized Tool Selection
        if any(w in lowered for w in ["meeting", "meetings", "calendar", "call"]):
            tool_used = "search_meeting_requests"
            stmt = (
                select(EmailMessage, EmailAnalysis)
                .join(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
                .where(
                    EmailMessage.workspace_id == workspace_id,
                    EmailAnalysis.meeting_requested == True,
                )
                .order_by(EmailMessage.message_date.desc())
                .limit(5)
            )
            res = await db.execute(stmt)
            rows = res.all()
            result_data = [
                {
                    "from_name": msg.from_name or msg.from_email,
                    "from_email": msg.from_email,
                    "subject": msg.subject,
                    "summary": ana.short_summary,
                    "requested_action": ana.requested_action,
                }
                for msg, ana in rows
            ]
            if result_data:
                content = f"I found {len(result_data)} meeting requests in your workspace:\n\n" + "\n".join(
                    [f"• **{m['from_name']}** ({m['from_email']}) — *{m['subject']}*\n  Summary: {m['summary']}" for m in result_data]
                )
            else:
                content = "There are currently no meeting requests detected in your connected mailboxes. Inbound meeting requests will appear here automatically."

        elif any(w in lowered for w in ["important email", "priority inbox", "unread", "inbox", "replies"]):
            tool_used = "search_priority_inbox"
            stmt = (
                select(EmailMessage, EmailAnalysis)
                .outerjoin(EmailAnalysis, EmailAnalysis.email_message_id == EmailMessage.id)
                .where(
                    EmailMessage.workspace_id == workspace_id,
                    EmailMessage.is_archived == False,
                    or_(
                        EmailAnalysis.priority.in_(["CRITICAL", "HIGH", "MEETING_REQUEST", "INTERESTED", "NEEDS_FOLLOWUP"]),
                        EmailMessage.is_read == False,
                    ),
                )
                .order_by(EmailMessage.message_date.desc())
                .limit(5)
            )
            res = await db.execute(stmt)
            rows = res.all()
            result_data = [
                {
                    "from_name": msg.from_name or msg.from_email,
                    "from_email": msg.from_email,
                    "subject": msg.subject,
                    "priority": ana.priority if ana else "NORMAL",
                    "summary": ana.short_summary if ana else msg.snippet,
                }
                for msg, ana in rows
            ]
            if result_data:
                content = f"Here are your latest important/priority emails:\n\n" + "\n".join(
                    [f"• [{m['priority']}] **{m['from_name']}**: *{m['subject']}*\n  {m['summary']}" for m in result_data]
                )
            else:
                content = "Your inbox is clear of urgent priority items. All received emails have been addressed or archived."

        elif any(w in lowered for w in ["best prospect", "top lead", "score", "leads", "prospects"]):
            tool_used = "search_leads"
            stmt = select(Lead).where(Lead.workspace_id == workspace_id).order_by(Lead.ai_score.desc().nullslast()).limit(5)
            res = await db.execute(stmt)
            leads = res.scalars().all()
            result_data = [
                {"id": str(l.id), "name": l.full_name or f"{l.first_name or ''} {l.last_name or ''}".strip() or l.email, "email": l.email, "score": l.ai_score or 50}
                for l in leads
            ]
            if result_data:
                content = f"I retrieved your top prospects based on fit score in this workspace:\n\n" + "\n".join(
                    [f"• **{l['name']}** ({l['email']}) — AI Fit Score: {l['score']}/100" for l in result_data]
                )
            else:
                content = "No leads found in this workspace yet. You can import leads from CSV or create them in the Leads section."

        elif any(w in lowered for w in ["campaign", "performance", "reply rate", "campaigns"]):
            tool_used = "campaign_analytics"
            stmt = select(Campaign).where(Campaign.workspace_id == workspace_id).order_by(Campaign.created_at.desc()).limit(5)
            res = await db.execute(stmt)
            campaigns = res.scalars().all()
            result_data = [
                {
                    "name": c.name,
                    "status": str(c.status),
                    "sent": c.sent_count,
                    "replies": c.replies_count,
                    "interested": c.interested_count,
                }
                for c in campaigns
            ]
            if result_data:
                content = f"Here is the performance breakdown for your campaigns:\n\n" + "\n".join(
                    [f"• **{c['name']}** [{c['status']}] — {c['sent']} sent, {c['replies']} replies ({c['interested']} interested)" for c in result_data]
                )
            else:
                content = "No campaigns created yet. Create a campaign to start sending automated sequences."

        elif any(w in lowered for w in ["deal", "pipeline", "crm", "opportunities", "revenue"]):
            tool_used = "search_deals"
            stmt = select(Deal).where(Deal.workspace_id == workspace_id).order_by(Deal.value.desc()).limit(5)
            res = await db.execute(stmt)
            deals = res.scalars().all()
            result_data = [
                {"id": str(d.id), "title": d.title, "value": f"${d.value:,.2f}"}
                for d in deals
            ]
            if result_data:
                content = f"Here are your highest-value CRM opportunities:\n\n" + "\n".join(
                    [f"• **{d['title']}** — Value: {d['value']}" for d in result_data]
                )
            else:
                content = "No open deals in the pipeline yet. Deals can be created as prospects convert from campaigns."

        else:
            # Default Workspace High-Level Intelligence Summary
            stmt_leads = select(Lead).where(Lead.workspace_id == workspace_id)
            res_leads = await db.execute(stmt_leads)
            total_leads = len(res_leads.scalars().all())

            stmt_camps = select(Campaign).where(Campaign.workspace_id == workspace_id)
            res_camps = await db.execute(stmt_camps)
            total_camps = len(res_camps.scalars().all())

            stmt_inbox = select(EmailMessage).where(EmailMessage.workspace_id == workspace_id)
            res_inbox = await db.execute(stmt_inbox)
            total_inbox = len(res_inbox.scalars().all())

            content = (
                f"**Workspace Summary**:\n\n"
                f"• **Total Leads**: {total_leads}\n"
                f"• **Campaigns**: {total_camps}\n"
                f"• **Synced Inbound Emails**: {total_inbox}\n\n"
                f"Ask me about meeting requests, priority emails, campaign performance, or prospect scores!"
            )
            result_data = {"total_leads": total_leads, "total_campaigns": total_camps, "total_emails": total_inbox}

        # 3. Optional Groq Synthesis if GROQ_API_KEY is active
        if provider.is_configured():
            try:
                system_prompt = (
                    "You are Sandesh AI Copilot, a B2B sales outreach assistant. "
                    "Synthesize the user query and the retrieved database tool results into a helpful, professional response. "
                    "Do NOT invent ungrounded data. Use only the provided context."
                )
                user_input = f"User Query: {prompt}\nRetrieved Context Data: {result_data}"
                content = await provider.generate_text(prompt=user_input, system_prompt=system_prompt)
            except Exception as e:
                logger.warning(f"Groq Copilot synthesis fallback to deterministic response: {e}")

        return {
            "role": "assistant",
            "content": content,
            "tool_calls": [{"tool": tool_used, "workspace_id": str(workspace_id), "data": result_data}],
        }
