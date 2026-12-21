"""Seed a rich demo user, organization, workspace, and live sample data across all features.

Idempotent: safe to run repeatedly. Refuses to run unless DEBUG is on.
Usage (from backend/):  python seed_demo.py
"""
import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.api.v1.plans import seed_default_plans_if_empty
from app.config import get_settings
from app.database import async_session
from app.models.models import (
    Automation,
    AutomationStep,
    Campaign,
    CampaignActivity,
    CampaignLead,
    CampaignStatus,
    Company,
    Deal,
    Email,
    EmailAnalysis,
    EmailMessage,
    EmailStatus,
    EmailTemplate,
    Experiment,
    ExperimentVariant,
    ICPProfile,
    Lead,
    LeadIntelligence,
    LeadStatus,
    Mailbox,
    MemberRole,
    Notification,
    Organization,
    OrganizationMember,
    PipelineStage,
    Plan,
    SendingDomain,
    Sequence,
    SequenceStep,
    StepType,
    Subscription,
    User,
    Workspace,
    WorkspaceOutreachSettings,
)
from app.utils.security import encrypt_secret

DEMO_EMAIL = "demo@sandesh.dev"
DEMO_ORG_SLUG = "sandesh-demo"

COMPANIES = [
    ("Northwind Analytics", "northwind.io", "SaaS", "51-200"),
    ("Brightpath Logistics", "brightpath.co", "Logistics", "201-500"),
    ("Helio Energy", "helioenergy.com", "Energy", "501-1000"),
    ("Vertex FinTech", "vertexfintech.com", "FinTech", "100-250"),
]

LEADS = [
    ("Priya", "Nair", "VP Sales", 0, LeadStatus.QUALIFIED, 92),
    ("Marcus", "Webb", "Head of Growth", 0, LeadStatus.NEW, 78),
    ("Elena", "Rossi", "COO", 1, LeadStatus.CONTACTED, 84),
    ("Arjun", "Mehta", "Director of Ops", 1, LeadStatus.REPLIED, 89),
    ("Sofia", "Lindqvist", "CMO", 2, LeadStatus.INTERESTED, 95),
    ("Daniel", "Okafor", "RevOps Manager", 2, LeadStatus.NEW, 71),
    ("Maya", "Patel", "CRO", 3, LeadStatus.INTERESTED, 94),
    ("Lucas", "Meyer", "VP Demand Gen", 3, LeadStatus.CONTACTED, 82),
]

DEFAULT_STAGES = ["Lead", "Qualified", "Meeting Booked", "Proposal", "Negotiation", "Closed Won"]


def _now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


async def seed() -> None:
    if not get_settings().debug:
        raise SystemExit("Refusing to seed demo data: DEBUG is not enabled.")

    async with async_session() as db:
        await seed_default_plans_if_empty(db)
        now = _now_naive()

        # 1. User, Organization, Membership, Workspace
        user = (await db.execute(select(User).where(User.email == DEMO_EMAIL))).scalar_one_or_none()
        if not user:
            user = User(email=DEMO_EMAIL, name="Demo User", is_active=True, is_verified=True)
            db.add(user)

        org = (await db.execute(select(Organization).where(Organization.slug == DEMO_ORG_SLUG))).scalar_one_or_none()
        if not org:
            org = Organization(name="Sandesh Demo", slug=DEMO_ORG_SLUG)
            db.add(org)
        await db.flush()

        member = (await db.execute(select(OrganizationMember).where(
            OrganizationMember.organization_id == org.id, OrganizationMember.user_id == user.id
        ))).scalar_one_or_none()
        if not member:
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))

        ws = (await db.execute(select(Workspace).where(Workspace.organization_id == org.id))).scalars().first()
        if not ws:
            ws = Workspace(organization_id=org.id, name="Demo Workspace", slug="demo-workspace")
            db.add(ws)
            await db.flush()

        # 2. Subscription (Pro plan)
        pro_plan = (await db.execute(select(Plan).where(Plan.code == "PRO"))).scalar_one_or_none()
        existing_sub = (await db.execute(select(Subscription).where(Subscription.organization_id == org.id))).scalar_one_or_none()
        if pro_plan and not existing_sub:
            db.add(Subscription(
                organization_id=org.id,
                plan_id=pro_plan.id,
                provider="local_mock",
                status="ACTIVE",
                billing_interval="monthly",
                current_period_start=now - timedelta(days=5),
                current_period_end=now + timedelta(days=25),
            ))

        # 3. Outreach settings
        outreach = (await db.execute(select(WorkspaceOutreachSettings).where(
            WorkspaceOutreachSettings.workspace_id == ws.id
        ))).scalar_one_or_none()
        if not outreach:
            db.add(WorkspaceOutreachSettings(
                workspace_id=ws.id,
                sender_name="Demo User",
                business_address="100 Market St, San Francisco, CA 94105",
                default_signature="Best,\nDemo User\nSandesh AI",
                emergency_paused=False,
            ))

        # 4. Companies & Leads
        companies = (await db.execute(select(Company).where(Company.workspace_id == ws.id))).scalars().all()
        if not companies:
            companies = []
            for name, domain, industry, size in COMPANIES:
                c = Company(
                    workspace_id=ws.id,
                    name=name,
                    domain=domain,
                    website=f"https://{domain}",
                    industry=industry,
                    company_size=size,
                )
                db.add(c)
                companies.append(c)
            await db.flush()

        leads = (await db.execute(select(Lead).where(Lead.workspace_id == ws.id))).scalars().all()
        if not leads:
            leads = []
            for first, last, title, ci, status, score in LEADS:
                comp = companies[ci % len(companies)]
                lead = Lead(
                    workspace_id=ws.id,
                    company_id=comp.id,
                    first_name=first,
                    last_name=last,
                    full_name=f"{first} {last}",
                    job_title=title,
                    status=status,
                    ai_score=score,
                    email=f"{first}.{last}@{comp.domain}".lower(),
                    source="CSV_IMPORT" if ci % 2 else "MANUAL",
                    last_contacted_at=now - timedelta(hours=ci * 6 + 2) if status != LeadStatus.NEW else None,
                    metadata_json={"ai_score": score},
                )
                db.add(lead)
                leads.append(lead)
            await db.flush()

        # 5. ICP Profile & Lead Intelligence
        icp = (await db.execute(select(ICPProfile).where(ICPProfile.workspace_id == ws.id))).scalars().first()
        if not icp:
            icp = ICPProfile(
                workspace_id=ws.id,
                name="Mid-Market B2B Revenue Leaders",
                description="VPs of Sales, CMOs, and Growth Leaders at 50-500 person SaaS & FinTech firms.",
                target_industries=["SaaS", "FinTech", "Logistics"],
                target_locations=["North America", "Europe"],
                target_company_sizes=["51-200", "201-500"],
                target_job_titles=["VP Sales", "CRO", "CMO", "Head of Growth"],
                pain_points=["Low cold reply rates", "Manual prospect research"],
                value_propositions=["AI personalization at scale", "Automated inbox triage"],
                status="ACTIVE",
                created_by=user.id,
            )
            db.add(icp)
            await db.flush()

        intel_existing = (await db.execute(select(LeadIntelligence).where(LeadIntelligence.workspace_id == ws.id))).scalars().first()
        if not intel_existing and leads:
            for lead in leads:
                score = lead.ai_score or 80
                db.add(LeadIntelligence(
                    workspace_id=ws.id,
                    lead_id=lead.id,
                    icp_id=icp.id,
                    base_score=max(0, score - 8),
                    ai_adjustment=8,
                    final_score=score,
                    qualified=score >= 80,
                    confidence=0.92 if score >= 85 else 0.78,
                    fit_summary=f"Strong match for {icp.name} based on seniority ({lead.job_title}) and target segment.",
                    positive_signals=["Decision-maker title", "Verified business email"],
                    negative_signals=[],
                    recommended_angle="Highlight 3x faster outbound personalization and reply triage.",
                    model="seed-demo",
                ))

        # 6. Mailbox
        mailbox = (await db.execute(select(Mailbox).where(Mailbox.workspace_id == ws.id))).scalars().first()
        if not mailbox:
            mailbox = Mailbox(
                workspace_id=ws.id,
                display_name="Demo Outreach Mailbox",
                from_name="Demo User",
                email="outreach@sandesh.dev",
                provider="Generic SMTP",
                auth_type="PASSWORD",
                smtp_host="localhost",
                smtp_port=1025,
                username="outreach@sandesh.dev",
                encrypted_password=encrypt_secret("demo-local-only"),
                smtp_encryption="NONE",
                status="CONNECTED",
                sync_status="IDLE",
                is_active=True,
                is_default=True,
                daily_limit=250,
                sent_today=14,
            )
            db.add(mailbox)
            await db.flush()

        # 7. Sending Domain
        domain = (await db.execute(select(SendingDomain).where(SendingDomain.workspace_id == ws.id))).scalars().first()
        if not domain:
            from app.services.domain_service import generate_dkim_keypair
            keys = generate_dkim_keypair()
            db.add(SendingDomain(
                workspace_id=ws.id,
                name="mail.sandesh.dev",
                status="VERIFIED",
                dkim_selector="sandesh",
                dkim_public_key=keys["public_b64"],
                dkim_private_key_encrypted=encrypt_secret(keys["private_pem"]),
                spf_verified=True,
                dkim_verified=True,
                dmarc_verified=True,
                daily_limit=500,
                transport="relay",
                verified_at=now - timedelta(days=3),
            ))

        # 8. Campaign + Sequence + Enrolled Leads + Activity + Emails
        campaign = (await db.execute(select(Campaign).where(Campaign.workspace_id == ws.id))).scalars().first()
        if not campaign:
            campaign = Campaign(
                workspace_id=ws.id,
                mailbox_id=mailbox.id,
                icp_id=icp.id,
                name="Q4 Enterprise SaaS Outbound",
                description="Multi-step personalized campaign targeting VP Sales & RevOps leaders.",
                status=CampaignStatus.ACTIVE,
                daily_limit=100,
                recipients_count=len(leads),
                sent_count=48,
                replies_count=9,
                interested_count=4,
                bounced_count=1,
                created_by=user.id,
                started_at=now - timedelta(days=6),
            )
            db.add(campaign)
            await db.flush()

            seq = Sequence(
                workspace_id=ws.id,
                campaign_id=campaign.id,
                name="Enterprise 3-Touch Cadence",
                description="Intro email, 3-day delay, and case study follow-up.",
            )
            db.add(seq)
            await db.flush()
            db.add_all([
                SequenceStep(
                    sequence_id=seq.id, order_index=0, position=1, step_type=StepType.EMAIL,
                    delay_value=0, delay_unit="DAYS", delay_days=0,
                    subject_template="Quick question about {{company}}'s outbound speed",
                    body_template="Hi {{first_name}},\n\nNoticed {{company}} is scaling revenue ops. Worth a 10-min chat this week?",
                ),
                SequenceStep(
                    sequence_id=seq.id, order_index=1, position=2, step_type=StepType.WAIT,
                    delay_value=3, delay_unit="DAYS", delay_days=3,
                ),
                SequenceStep(
                    sequence_id=seq.id, order_index=2, position=3, step_type=StepType.EMAIL,
                    delay_value=0, delay_unit="DAYS", delay_days=0,
                    subject_template="Re: Quick question about {{company}}",
                    body_template="Hi {{first_name}},\n\nWanted to bubble this up with a 1-page benchmark from teams like {{company}}.",
                ),
            ])

            for idx, lead in enumerate(leads):
                cl_status = "REPLIED" if lead.status in (LeadStatus.REPLIED, LeadStatus.INTERESTED) else "SENT"
                db.add(CampaignLead(
                    workspace_id=ws.id,
                    campaign_id=campaign.id,
                    lead_id=lead.id,
                    status=cl_status,
                    current_step=2 if idx % 2 else 1,
                ))

            db.add_all([
                CampaignActivity(
                    workspace_id=ws.id, campaign_id=campaign.id, actor_user_id=user.id,
                    type="CAMPAIGN_STARTED", description="Launched Q4 Enterprise SaaS Outbound sequence.",
                    created_at=now - timedelta(days=6),
                ),
                CampaignActivity(
                    workspace_id=ws.id, campaign_id=campaign.id, actor_user_id=user.id,
                    type="REPLY_RECEIVED", description="Positive reply from Sofia Lindqvist (Helio Energy).",
                    created_at=now - timedelta(hours=3),
                ),
            ])

            # Weekly email send history so charts & email logs populate immediately
            for i in range(7):
                day_dt = now - timedelta(days=6 - i)
                count_for_day = 2 + (i % 4)
                for j in range(count_for_day):
                    target = leads[(i + j) % len(leads)]
                    db.add(Email(
                        workspace_id=ws.id,
                        campaign_id=campaign.id,
                        lead_id=target.id,
                        mailbox_id=mailbox.id,
                        subject=f"Quick idea for {target.job_title} at demo account",
                        body="Hi there, wanted to share a tailored benchmark.",
                        to_email=target.email or "lead@example.com",
                        from_email=mailbox.email,
                        status=EmailStatus.DELIVERED if j < count_for_day - 1 or i % 2 else EmailStatus.SENT,
                        idempotency_key=f"demo-seed-{i}-{j}-{target.id}",
                        sent_at=day_dt - timedelta(hours=j),
                        created_at=day_dt - timedelta(hours=j),
                        open_count=1 if (i + j) % 2 == 0 else 0,
                        click_count=1 if (i + j) % 5 == 0 else 0,
                    ))

        # 9. Unified Inbox Messages + AI Analyses
        msg_existing = (await db.execute(select(EmailMessage).where(EmailMessage.workspace_id == ws.id))).scalars().first()
        if not msg_existing:
            sample_messages = [
                (
                    "Sofia Lindqvist", "sofia.lindqvist@helioenergy.com",
                    "Re: Quick question about Helio Energy's outbound speed",
                    "Hi Demo User — this looks very timely. Could we book 20 minutes Thursday afternoon to walk through pricing?",
                    "POSITIVE", "MEETING_REQUEST", True, False, 96,
                ),
                (
                    "Arjun Mehta", "arjun.mehta@brightpath.co",
                    "Re: Outbound automation benchmark",
                    "Interested in learning how you handle deliverability and DKIM warmup across multiple domains.",
                    "POSITIVE", "INTERESTED", False, True, 85,
                ),
                (
                    "Maya Patel", "maya.patel@vertexfintech.com",
                    "Re: Q4 pipeline ideas for Vertex FinTech",
                    "Looping in our RevOps lead next week — please send over a short overview deck.",
                    "POSITIVE", "HIGH", False, True, 80,
                ),
                (
                    "Elena Rossi", "elena.rossi@brightpath.co",
                    "Re: Follow-up on operations efficiency",
                    "Thanks for reaching out. We are busy with Q4 close right now, check back in January.",
                    "NEUTRAL", "NEEDS_FOLLOWUP", False, True, 55,
                ),
            ]
            for idx, (sender_name, sender_email, subj, body_txt, sentiment, priority, meeting, followup, urgency) in enumerate(sample_messages):
                em = EmailMessage(
                    workspace_id=ws.id,
                    mailbox_id=mailbox.id,
                    provider_message_id=f"demo-msg-{idx}",
                    thread_id=f"demo-thread-{idx}",
                    from_name=sender_name,
                    from_email=sender_email,
                    to_emails=[mailbox.email],
                    subject=subj,
                    body_text=body_txt,
                    snippet=body_txt[:120],
                    is_read=(idx >= 2),
                    is_starred=(idx == 0),
                    message_date=now - timedelta(hours=idx * 5 + 1),
                )
                db.add(em)
                await db.flush()
                db.add(EmailAnalysis(
                    workspace_id=ws.id,
                    email_message_id=em.id,
                    intent="MEETING_REQUEST" if meeting else ("INTERESTED" if sentiment == "POSITIVE" else "TIMING"),
                    sentiment=sentiment,
                    priority=priority,
                    urgency_score=urgency,
                    meeting_requested=meeting,
                    followup_needed=followup,
                    positive_reply=(sentiment == "POSITIVE"),
                    short_summary=body_txt[:100],
                    recommended_response=f"Hi {sender_name.split()[0]}, thanks for replying! I'd be happy to share details and lock in a quick slot this week.",
                    confidence_score=0.92,
                    model_used="seed-demo",
                ))

        # 10. Pipeline Stages & Deals
        stages = (await db.execute(select(PipelineStage).where(PipelineStage.workspace_id == ws.id).order_by(PipelineStage.order_index))).scalars().all()
        if not stages:
            stages = []
            for idx, sname in enumerate(DEFAULT_STAGES):
                st = PipelineStage(workspace_id=ws.id, name=sname, order_index=idx)
                db.add(st)
                stages.append(st)
            await db.flush()

        deals_existing = (await db.execute(select(Deal).where(Deal.workspace_id == ws.id))).scalars().first()
        if not deals_existing and leads and len(stages) >= 6:
            db.add_all([
                Deal(workspace_id=ws.id, lead_id=leads[4].id, stage_id=stages[2].id, title="Helio Energy — Annual Growth", value=24000, notes="Demo requested for Thursday."),
                Deal(workspace_id=ws.id, lead_id=leads[3].id, stage_id=stages[1].id, title="Brightpath Logistics — Pilot", value=12000, notes="Evaluating multi-domain warmup."),
                Deal(workspace_id=ws.id, lead_id=leads[6].id, stage_id=stages[3].id, title="Vertex FinTech — Scale Plan", value=36000, notes="Overview deck requested."),
                Deal(workspace_id=ws.id, lead_id=leads[0].id, stage_id=stages[5].id, title="Northwind Analytics — Team", value=18000, notes="Signed Q4 agreement."),
            ])

        # 11. Automation
        auto_existing = (await db.execute(select(Automation).where(Automation.workspace_id == ws.id))).scalars().first()
        if not auto_existing:
            auto = Automation(
                workspace_id=ws.id,
                name="Route High-Intent Replies to Slack",
                description="Notify sales channel and create a follow-up task when a prospect requests a meeting.",
                status="ACTIVE",
                trigger_type="REPLY_RECEIVED",
                trigger_config={"conditions": [{"field": "reply_classification", "operator": "==", "value": "INTERESTED"}]},
                created_by=user.id,
                last_run_at=now - timedelta(hours=2),
            )
            db.add(auto)
            await db.flush()
            db.add(AutomationStep(automation_id=auto.id, position=1, type="CREATE_TASK", config={"title": "Follow up with interested lead"}))

        # 12. Experiment
        exp_existing = (await db.execute(select(Experiment).where(Experiment.workspace_id == ws.id))).scalars().first()
        if not exp_existing and campaign:
            exp = Experiment(
                workspace_id=ws.id,
                campaign_id=campaign.id,
                name="Intro Subject Line Test",
                status="RUNNING",
            )
            db.add(exp)
            await db.flush()
            db.add_all([
                ExperimentVariant(
                    experiment_id=exp.id, name="Variant A", weight=50,
                    subject_template="Quick question about {{company}}'s outbound speed",
                    body_template="Hi {{first_name}}, worth a quick chat?",
                ),
                ExperimentVariant(
                    experiment_id=exp.id, name="Variant B", weight=50,
                    subject_template="Idea to boost {{company}}'s reply rate",
                    body_template="Hi {{first_name}}, sharing a 2-minute benchmark.",
                ),
            ])

        # 13. Notification
        notif_existing = (await db.execute(select(Notification).where(Notification.workspace_id == ws.id))).scalars().first()
        if not notif_existing:
            db.add_all([
                Notification(
                    workspace_id=ws.id, user_id=user.id, type="MEETING_REQUEST",
                    title="Meeting requested by Sofia Lindqvist",
                    message="Helio Energy CMO asked for a 20-minute walkthrough Thursday.",
                    link="/inbox", is_read=False,
                ),
                Notification(
                    workspace_id=ws.id, user_id=user.id, type="CAMPAIGN_MILESTONE",
                    title="Q4 Enterprise SaaS Outbound reached 48 sends",
                    message="9 replies received (18.8% reply rate).",
                    link="/campaigns", is_read=False,
                ),
            ])

        # 14. Custom Email Template
        tmpl_existing = (await db.execute(select(EmailTemplate).where(EmailTemplate.workspace_id == ws.id))).scalars().first()
        if not tmpl_existing:
            db.add(EmailTemplate(
                workspace_id=ws.id, name="Executive Benchmark Teaser", category="Cold Outreach",
                subject="How {{company}} peers cut outbound ramp time",
                body="Hi {{first_name}},\n\nTeams like {{company}} are automating research and reply triage to book 2x more meetings.\n\nOpen to a 10-minute look?",
                tone="Consultative", is_system=False, created_by=user.id,
            ))

        await db.commit()
        print(f"Demo ready: user={DEMO_EMAIL} org={org.id} workspace={ws.id}")
        print(f"DEMO_IDS {user.id} {org.id} {ws.id}")


if __name__ == "__main__":
    asyncio.run(seed())
