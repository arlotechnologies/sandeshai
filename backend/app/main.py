"""Nexsas AI Outreach Platform — FastAPI Main Entrypoint."""

# Use the operating system's certificate store for outbound HTTPS (Groq, Gmail, webhooks...).
# Fixes CERTIFICATE_VERIFY_FAILED behind corporate proxies / antivirus TLS inspection while keeping
# full certificate verification on. Optional: silently skipped when truststore isn't installed.
try:
    import truststore

    truststore.inject_into_ssl()
except Exception:  # pragma: no cover
    pass

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.config import get_settings
from app.database import engine, Base, sync_schema

# Phase 1 routers
from app.api.v1.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.api.v1.organizations import router as org_router
from app.api.v1.workspaces import router as ws_router
from app.api.v1.onboarding import router as onboarding_router
from app.api.v1.dashboard import router as dashboard_router

# Phase 2 routers
from app.api.v1.leads import router as leads_router
from app.api.v1.companies import router as companies_router
from app.api.v1.notes import router as notes_router
from app.api.v1.tags import router as tags_router
from app.api.v1.imports import router as imports_router
from app.api.v1.activities import router as activities_router

# Phase 3 routers
from app.api.v1.ai import router as ai_router
from app.api.v1.icps import router as icp_router
from app.api.v1.offering import router as offering_router

# Phase 4-6 routers
from app.api.v1.campaigns import router as campaigns_router
from app.api.v1.sequences import router as sequences_router
from app.api.v1.mailboxes import router as mailboxes_router
from app.api.v1.suppressions import router as suppressions_router
from app.api.v1.outreach_settings import router as outreach_settings_router
from app.api.v1.public_unsubscribe import router as public_unsubscribe_router
from app.api.v1.conversations import router as conversations_router
from app.api.v1.deals import router as deals_router
from app.api.v1.analytics_api import router as analytics_router
from app.api.v1.automations import router as automations_router
from app.api.v1.webhooks import router as webhooks_router
from app.api.v1.api_keys import router as api_keys_router
from app.api.v1.integrations import router as integrations_router
from app.api.v1.public_api import router as public_api_router
from app.api.v1.domains import router as domains_router
from app.api.v1.transactional import router as transactional_router
from app.api.v1.tracking import router as tracking_router
from app.api.v1.agent import router as agent_router
from app.api.v1.email_logs import router as email_logs_router
from app.api.v1.inbound_events import router as inbound_events_router
from app.api.v1.audiences import router as audiences_router
from app.api.v1.broadcasts import router as broadcasts_router
from app.api.v1.pipelines import router as pipelines_router
# Phase 7 routers & Security
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.api.v1.members import router as members_router
from app.api.v1.invitations import router as invitations_router
from app.api.v1.platform_admin import router as platform_admin_router
from app.api.v1.audit_logs import router as audit_logs_router
from app.api.v1.data_management import router as data_management_router

from app.config import get_settings, validate_production_secrets

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup & Shutdown lifecycle events."""
    validate_production_secrets(settings)
    async with engine.begin() as conn:
        added = await sync_schema(conn)
        if added:
            logging.getLogger(__name__).warning(f"Schema sync added columns: {added}")
    try:  # make sure FREE/STARTER/PRO/BUSINESS plans exist so quotas apply from the first request
        from app.api.v1.plans import seed_default_plans_if_empty
        from app.database import AsyncSessionLocal
        async with AsyncSessionLocal() as seed_db:
            await seed_default_plans_if_empty(seed_db)
    except Exception:
        logging.getLogger(__name__).exception("Could not seed default plans")
    inline_task = None
    if settings.bulk_inline_worker:
        import asyncio
        from app.services.bulk_sender import inline_worker_loop
        inline_task = asyncio.create_task(inline_worker_loop())
    smtp_controller = None
    if settings.inbound_smtp_host and settings.direct_enabled:
        try:
            from app.database import AsyncSessionLocal
            from app.inbound_smtp import start_inbound_smtp
            smtp_controller = start_inbound_smtp(AsyncSessionLocal, settings.inbound_smtp_host, settings.inbound_smtp_port)
        except Exception:
            logging.getLogger(__name__).exception("Could not start the inbound bounce receiver")
    try:
        yield
    finally:
        if inline_task:
            inline_task.cancel()
        if smtp_controller:
            smtp_controller.stop()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Production Security Headers Middleware
app.add_middleware(SecurityHeadersMiddleware)

# Dynamic CORS middleware configuration (never pair wildcard '*' with allow_credentials=True)
cors_origins = [o.strip() for o in settings.allowed_cors_origins.split(",") if o.strip() and o.strip() != "*"]
if settings.debug or not cors_origins:
    for dev_origin in [settings.app_url, "http://localhost:3000", "http://127.0.0.1:3000"]:
        if dev_origin and dev_origin not in cors_origins:
            cors_origins.append(dev_origin)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Do not expose internal stack trace in production error responses."""
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again later."},
    )


# Include API v1 Routers — Phase 1
app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(org_router, prefix="/api/v1")
app.include_router(ws_router, prefix="/api/v1")
app.include_router(onboarding_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")

# Include API v1 Routers — Phase 2
app.include_router(leads_router, prefix="/api/v1")
app.include_router(companies_router, prefix="/api/v1")
app.include_router(notes_router, prefix="/api/v1")
app.include_router(tags_router, prefix="/api/v1")
app.include_router(imports_router, prefix="/api/v1")
app.include_router(activities_router, prefix="/api/v1")

# Include API v1 Routers — Phase 3
app.include_router(ai_router, prefix="/api/v1")
app.include_router(icp_router, prefix="/api/v1")
app.include_router(offering_router, prefix="/api/v1")

from app.api.v1.inbox import router as inbox_router
from app.api.v1.notifications import router as notifications_router

# Include API v1 Routers — Phase 4-6
app.include_router(campaigns_router, prefix="/api/v1")
app.include_router(sequences_router, prefix="/api/v1")
app.include_router(mailboxes_router, prefix="/api/v1")
app.include_router(inbox_router, prefix="/api/v1")
app.include_router(notifications_router, prefix="/api/v1")
app.include_router(suppressions_router, prefix="/api/v1")
app.include_router(outreach_settings_router, prefix="/api/v1")
app.include_router(public_unsubscribe_router)
app.include_router(conversations_router, prefix="/api/v1")
app.include_router(deals_router, prefix="/api/v1")
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(automations_router, prefix="/api/v1")
app.include_router(webhooks_router, prefix="/api/v1")
app.include_router(api_keys_router, prefix="/api/v1")
app.include_router(integrations_router, prefix="/api/v1")
app.include_router(public_api_router, prefix="/api/v1")
app.include_router(domains_router, prefix="/api/v1")
app.include_router(transactional_router, prefix="/api/v1")
app.include_router(tracking_router, prefix="/api/v1")
app.include_router(agent_router, prefix="/api/v1")
app.include_router(email_logs_router, prefix="/api/v1")
app.include_router(inbound_events_router, prefix="/api/v1")
app.include_router(audiences_router, prefix="/api/v1")
app.include_router(broadcasts_router, prefix="/api/v1")
app.include_router(pipelines_router, prefix="/api/v1")

# Phase 9 routers — Monetization & Billing
from app.api.v1.plans import router as plans_router
from app.api.v1.billing import router as billing_router

# Include API v1 Routers — Phase 7-9
app.include_router(members_router, prefix="/api/v1")
app.include_router(invitations_router, prefix="/api/v1")
app.include_router(platform_admin_router, prefix="/api/v1")
app.include_router(audit_logs_router, prefix="/api/v1")
app.include_router(data_management_router, prefix="/api/v1")
app.include_router(plans_router, prefix="/api/v1")
app.include_router(billing_router, prefix="/api/v1")

# Phase 10 routers — AI Copilot, Analytics, A/B Testing, Enrichment & Templates
from app.api.v1.copilot import router as copilot_router
from app.api.v1.experiments import router as experiments_router
from app.api.v1.enrichment import router as enrichment_router
from app.api.v1.smart_lists import router as smart_lists_router
from app.api.v1.templates import router as templates_router
from app.api.v1.analytics_advanced import router as analytics_advanced_router

app.include_router(copilot_router, prefix="/api/v1")
app.include_router(experiments_router, prefix="/api/v1")
app.include_router(enrichment_router, prefix="/api/v1")
app.include_router(smart_lists_router, prefix="/api/v1")
app.include_router(templates_router, prefix="/api/v1")
app.include_router(analytics_advanced_router, prefix="/api/v1")





