"""Seed a demo user, organization, workspace and sample CRM data for local dev.

Idempotent: safe to run repeatedly. Refuses to run unless DEBUG is on.
Usage (from backend/):  python seed_demo.py
"""
import asyncio

from sqlalchemy import select

from app.config import get_settings
from app.database import async_session
from app.models.models import (
    Company, Lead, LeadStatus, MemberRole, Organization, OrganizationMember, User, Workspace,
)

DEMO_EMAIL = "demo@sandesh.dev"
DEMO_ORG_SLUG = "sandesh-demo"

COMPANIES = [
    ("Northwind Analytics", "northwind.io", "SaaS", "51-200"),
    ("Brightpath Logistics", "brightpath.co", "Logistics", "201-500"),
    ("Helio Energy", "helioenergy.com", "Energy", "501-1000"),
]
LEADS = [
    ("Priya", "Nair", "VP Sales", 0, LeadStatus.QUALIFIED),
    ("Marcus", "Webb", "Head of Growth", 0, LeadStatus.NEW),
    ("Elena", "Rossi", "COO", 1, LeadStatus.CONTACTED),
    ("Arjun", "Mehta", "Director of Ops", 1, LeadStatus.REPLIED),
    ("Sofia", "Lindqvist", "CMO", 2, LeadStatus.INTERESTED),
    ("Daniel", "Okafor", "RevOps Manager", 2, LeadStatus.NEW),
]


async def seed() -> None:
    if not get_settings().debug:
        raise SystemExit("Refusing to seed demo data: DEBUG is not enabled.")

    async with async_session() as db:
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
            OrganizationMember.organization_id == org.id, OrganizationMember.user_id == user.id))).scalar_one_or_none()
        if not member:
            db.add(OrganizationMember(organization_id=org.id, user_id=user.id, role=MemberRole.OWNER))

        ws = (await db.execute(select(Workspace).where(Workspace.organization_id == org.id))).scalars().first()
        if not ws:
            ws = Workspace(organization_id=org.id, name="Demo Workspace", slug="demo-workspace")
            db.add(ws)
            await db.flush()

            companies = []
            for name, domain, industry, size in COMPANIES:
                c = Company(workspace_id=ws.id, name=name, domain=domain, website=f"https://{domain}",
                            industry=industry, company_size=size)
                db.add(c)
                companies.append(c)
            await db.flush()
            for first, last, title, ci, status in LEADS:
                db.add(Lead(workspace_id=ws.id, company_id=companies[ci].id, first_name=first, last_name=last,
                            full_name=f"{first} {last}", job_title=title, status=status,
                            email=f"{first}.{last}@{companies[ci].domain}".lower(), source="MANUAL"))
        await db.commit()
        print(f"Demo ready: user={DEMO_EMAIL} org={org.id} workspace={ws.id}")
        print(f"DEMO_IDS {user.id} {org.id} {ws.id}")


if __name__ == "__main__":
    asyncio.run(seed())
