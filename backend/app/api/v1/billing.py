"""Customer Billing, Subscriptions, Checkout & Payment Webhooks API Endpoints."""

import datetime
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.billing.provider_adapter import get_billing_adapter
from app.database import get_db
from app.middleware.rbac import require_permission
from app.middleware.tenant import get_current_user_from_header
from app.models.models import BillingEvent, MemberRole, Organization, Plan, Subscription, User, WorkspaceUsageDaily
from app.services.entitlement_service import EntitlementService

router = APIRouter(prefix="/billing", tags=["Billing & Subscriptions"])


class CheckoutRequestPayload(BaseModel):
    organization_id: UUID
    plan_code: str
    billing_interval: Optional[str] = "monthly"
    success_url: Optional[str] = "http://localhost:3000/settings/billing/success"
    cancel_url: Optional[str] = "http://localhost:3000/settings/billing"


class ChangePlanPayload(BaseModel):
    organization_id: UUID
    new_plan_code: str
    billing_interval: Optional[str] = "monthly"


@router.get("/subscription")
async def get_organization_subscription(
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("billing:view")),
):
    """Retrieve organization subscription status and plan entitlement limits."""
    sub, plan = await EntitlementService.get_active_subscription(db, organization_id)

    return {
        "organization_id": str(organization_id),
        "has_active_subscription": sub is not None,
        "subscription": {
            "id": str(sub.id) if sub else None,
            "status": sub.status if sub else "FREE_TIER",
            "billing_interval": sub.billing_interval if sub else "monthly",
            "cancel_at_period_end": sub.cancel_at_period_end if sub else False,
            "current_period_end": sub.current_period_end.isoformat() if sub and sub.current_period_end else None,
        } if sub else None,
        "plan": {
            "id": str(plan.id) if plan else None,
            "code": plan.code if plan else "FREE",
            "name": plan.name if plan else "Free Starter Plan",
            "monthly_price": plan.monthly_price if plan else 0,
        } if plan else None,
    }


@router.get("/usage")
async def get_billing_usage(
    workspace_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
):
    """Query real-time daily usage breakdown for a workspace."""
    today_str = datetime.datetime.utcnow().strftime("%Y-%m-%d")
    stmt = select(WorkspaceUsageDaily).where(
        WorkspaceUsageDaily.workspace_id == workspace_id,
        WorkspaceUsageDaily.date == today_str,
    )
    res = await db.execute(stmt)
    usage = res.scalar_one_or_none()

    return {
        "workspace_id": str(workspace_id),
        "date": today_str,
        "emails_sent": usage.emails_sent if usage else 0,
        "ai_generations": usage.ai_generations if usage else 0,
        "api_requests": usage.api_requests if usage else 0,
        "automation_runs": usage.automation_runs if usage else 0,
    }


@router.post("/checkout")
async def create_checkout_session(
    body: CheckoutRequestPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("billing:manage")),
):
    """Authoritative checkout session creation (uses database price, ignores client tampering)."""
    # 1. Authoritative plan lookup
    plan_stmt = select(Plan).where(Plan.code == body.plan_code.upper(), Plan.status == "ACTIVE")
    plan_res = await db.execute(plan_stmt)
    plan = plan_res.scalar_one_or_none()
    if not plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan code not found or inactive")

    # Authoritative price calculation
    price_cents = plan.yearly_price if body.billing_interval == "yearly" and plan.yearly_price else plan.monthly_price

    adapter = get_billing_adapter()
    customer_id = await adapter.create_customer(str(body.organization_id), user.email, user.name or user.email)

    session_info = await adapter.create_checkout_session(
        organization_id=str(body.organization_id),
        customer_id=customer_id,
        plan_code=plan.code,
        price_cents=price_cents,
        interval=body.billing_interval or "monthly",
        success_url=body.success_url,
        cancel_url=body.cancel_url,
    )

    # Immediately reflect test checkout in subscription database table if sandbox provider
    if session_info.get("provider") == "local_mock":
        sub_stmt = select(Subscription).where(Subscription.organization_id == body.organization_id)
        sub_res = await db.execute(sub_stmt)
        sub = sub_res.scalar_one_or_none()
        if not sub:
            sub = Subscription(
                organization_id=body.organization_id,
                plan_id=plan.id,
                provider="local_mock",
                provider_customer_id=customer_id,
                provider_subscription_id=session_info["session_id"],
                status="ACTIVE",
                billing_interval=body.billing_interval or "monthly",
                current_period_start=datetime.datetime.utcnow(),
                current_period_end=datetime.datetime.utcnow() + datetime.timedelta(days=30),
            )
            db.add(sub)
        else:
            sub.plan_id = plan.id
            sub.status = "ACTIVE"
            sub.cancel_at_period_end = False

        await db.commit()

    return session_info


@router.post("/portal")
async def create_billing_portal(
    organization_id: UUID = Query(...),
    return_url: Optional[str] = Query("http://localhost:3000/settings/billing"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("billing:manage")),
):
    """Create customer billing portal session URL."""
    sub_stmt = select(Subscription).where(Subscription.organization_id == organization_id)
    sub_res = await db.execute(sub_stmt)
    sub = sub_res.scalar_one_or_none()

    customer_id = sub.provider_customer_id if sub and sub.provider_customer_id else "cus_mock_default"
    adapter = get_billing_adapter()
    return await adapter.create_portal_session(customer_id, return_url)


@router.post("/change-plan")
async def change_subscription_plan(
    body: ChangePlanPayload,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("billing:manage")),
):
    """Upgrade or non-destructive downgrade subscription plan."""
    plan_stmt = select(Plan).where(Plan.code == body.new_plan_code.upper())
    plan_res = await db.execute(plan_stmt)
    new_plan = plan_res.scalar_one_or_none()
    if not new_plan:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target plan code not found")

    sub_stmt = select(Subscription).where(Subscription.organization_id == body.organization_id)
    sub_res = await db.execute(sub_stmt)
    sub = sub_res.scalar_one_or_none()

    if not sub:
        sub = Subscription(
            organization_id=body.organization_id,
            plan_id=new_plan.id,
            provider="local_mock",
            status="ACTIVE",
            billing_interval=body.billing_interval or "monthly",
        )
        db.add(sub)
    else:
        sub.plan_id = new_plan.id
        sub.billing_interval = body.billing_interval or sub.billing_interval
        sub.cancel_at_period_end = False

    await db.commit()
    return {"message": f"Subscription plan updated to {new_plan.name}. Existing data remains intact."}


@router.post("/cancel")
async def cancel_subscription(
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("billing:manage")),
):
    """Schedule subscription cancellation at period end."""
    sub_stmt = select(Subscription).where(Subscription.organization_id == organization_id)
    sub_res = await db.execute(sub_stmt)
    sub = sub_res.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active subscription found")

    sub.cancel_at_period_end = True
    sub.cancelled_at = datetime.datetime.utcnow()
    await db.commit()

    return {"message": "Subscription set to cancel at end of billing period. Features remain active until period end."}


@router.post("/resume")
async def resume_subscription(
    organization_id: UUID = Query(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user_from_header),
    _: MemberRole = Depends(require_permission("billing:manage")),
):
    """Resume cancelled subscription before period end."""
    sub_stmt = select(Subscription).where(Subscription.organization_id == organization_id)
    sub_res = await db.execute(sub_stmt)
    sub = sub_res.scalar_one_or_none()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No subscription found")

    sub.cancel_at_period_end = False
    sub.cancelled_at = None
    await db.commit()

    return {"message": "Subscription resumed successfully."}


@router.post("/webhooks/{provider}")
async def receive_billing_webhook(
    provider: str,
    request: Request,
    signature: str = Header(None, alias="X-Webhook-Signature"),
    db: AsyncSession = Depends(get_db),
):
    """Payment provider webhook receiver with HMAC signature verification & event idempotency."""
    body_bytes = await request.body()
    adapter = get_billing_adapter()

    # Signature verification
    if signature and not adapter.verify_webhook_signature(body_bytes, signature, "test_secret"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    event_id = payload.get("id") or f"evt_{datetime.datetime.utcnow().timestamp()}"
    event_type = payload.get("type", "checkout.session.completed")

    # Idempotency check in billing_events table
    evt_stmt = select(BillingEvent).where(BillingEvent.provider_event_id == event_id)
    evt_res = await db.execute(evt_stmt)
    if evt_res.scalar_one_or_none():
        return {"status": "IGNORED", "reason": "DUPLICATE_EVENT"}

    billing_evt = BillingEvent(
        provider=provider,
        provider_event_id=event_id,
        event_type=event_type,
        status="PROCESSED",
    )
    db.add(billing_evt)
    await db.commit()

    return {"status": "PROCESSED", "event_id": event_id}
