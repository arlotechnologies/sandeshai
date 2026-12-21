"""Customer Billing, Subscriptions, Checkout & Payment Webhooks API Endpoints."""

import datetime
from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.billing.provider_adapter import get_billing_adapter
from app.config import get_settings
from app.database import get_db
from app.middleware.rbac import require_permission
from app.middleware.tenant import get_current_user_from_header, verify_workspace_access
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
    await verify_workspace_access(workspace_id=workspace_id, user=user, db=db)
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
        period_days = 365 if body.billing_interval == "yearly" else 30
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
                current_period_end=datetime.datetime.utcnow() + datetime.timedelta(days=period_days),
            )
            db.add(sub)
        else:
            sub.plan_id = plan.id
            sub.status = "ACTIVE"
            sub.billing_interval = body.billing_interval or "monthly"
            sub.current_period_end = datetime.datetime.utcnow() + datetime.timedelta(days=period_days)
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

    cfg = get_settings()
    if cfg.billing_provider.lower() == "stripe" and (new_plan.monthly_price or 0) > 0:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail="Paid plan upgrades must go through Stripe checkout or the billing portal.",
        )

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


async def apply_stripe_event(db: AsyncSession, event_type: str, obj: dict) -> Optional[UUID]:
    """Mirror Stripe subscription state into our subscriptions table. Returns the organization it applied to."""
    meta = obj.get("metadata") or {}
    org_raw = meta.get("organization_id") or obj.get("client_reference_id")
    sub_id = obj.get("subscription") if event_type.startswith("checkout.") else obj.get("id")
    if event_type.startswith("invoice."):
        sub_id = obj.get("subscription")
    sub = None
    if sub_id:
        sub = (await db.execute(select(Subscription).where(Subscription.provider_subscription_id == sub_id))).scalar_one_or_none()
    if sub is None and org_raw:
        sub = (await db.execute(select(Subscription).where(Subscription.organization_id == UUID(org_raw)))).scalar_one_or_none()

    if event_type == "checkout.session.completed" and org_raw:
        plan = (await db.execute(select(Plan).where(Plan.code == (meta.get("plan_code") or "").upper()))).scalar_one_or_none()
        if plan is None:
            return None
        now = datetime.datetime.utcnow()
        if sub is None:
            sub = Subscription(organization_id=UUID(org_raw), plan_id=plan.id, provider="stripe")
            db.add(sub)
        sub.plan_id, sub.provider, sub.status = plan.id, "stripe", "ACTIVE"
        sub.provider_customer_id, sub.provider_subscription_id = obj.get("customer"), obj.get("subscription")
        sub.billing_interval = meta.get("interval") or "monthly"
        sub.current_period_start, sub.cancel_at_period_end = now, False
        return sub.organization_id
    if sub is None:
        return None
    if event_type in ("customer.subscription.created", "customer.subscription.updated"):
        status_map = {"active": "ACTIVE", "trialing": "TRIALING", "past_due": "PAST_DUE", "canceled": "CANCELLED", "unpaid": "PAST_DUE", "incomplete": "INCOMPLETE"}
        sub.status = status_map.get(obj.get("status"), sub.status)
        sub.cancel_at_period_end = bool(obj.get("cancel_at_period_end"))
        if obj.get("current_period_end"):
            sub.current_period_end = datetime.datetime.utcfromtimestamp(obj["current_period_end"])
    elif event_type == "customer.subscription.deleted":
        sub.status, sub.cancelled_at = "CANCELLED", datetime.datetime.utcnow()
    elif event_type == "invoice.payment_failed":
        sub.status = "PAST_DUE"
    elif event_type == "invoice.paid" and sub.status == "PAST_DUE":
        sub.status = "ACTIVE"
    return sub.organization_id


@router.post("/webhooks/{provider}")
async def receive_billing_webhook(
    provider: str,
    request: Request,
    signature: str = Header(None, alias="X-Webhook-Signature"),
    stripe_signature: str = Header(None, alias="Stripe-Signature"),
    db: AsyncSession = Depends(get_db),
):
    """Payment provider webhook receiver: verified signature, idempotent by event id."""
    from app.config import get_settings

    cfg = get_settings()
    body_bytes = await request.body()
    adapter = get_billing_adapter()
    is_stripe = cfg.billing_provider.lower() == "stripe"

    if is_stripe:  # real money: the signature is mandatory and checked against the configured secret
        if not cfg.stripe_webhook_secret or not adapter.verify_webhook_signature(body_bytes, stripe_signature or "", cfg.stripe_webhook_secret):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")
    elif cfg.env_name.lower() in ("production", "prod"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Mock billing webhooks are disabled in production.")
    elif signature and not adapter.verify_webhook_signature(body_bytes, signature, "test_secret"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")

    try:
        payload = await request.json()
    except Exception:
        payload = {}

    event_id = payload.get("id") or f"evt_{datetime.datetime.utcnow().timestamp()}"
    event_type = payload.get("type", "checkout.session.completed")

    evt_res = await db.execute(select(BillingEvent).where(BillingEvent.provider_event_id == event_id))
    if evt_res.scalar_one_or_none():
        return {"status": "IGNORED", "reason": "DUPLICATE_EVENT"}

    org_id = None
    if is_stripe:
        org_id = await apply_stripe_event(db, event_type, (payload.get("data") or {}).get("object") or {})

    db.add(BillingEvent(provider=provider, provider_event_id=event_id, organization_id=org_id, event_type=event_type,
                        status="PROCESSED" if (org_id or not is_stripe) else "IGNORED"))
    await db.commit()

    return {"status": "PROCESSED", "event_id": event_id}
