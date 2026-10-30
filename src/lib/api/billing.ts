/**
 * Customer Billing & Subscription Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface SubscriptionStatus {
  organization_id: string;
  has_active_subscription: boolean;
  subscription?: {
    id: string;
    status: string;
    billing_interval: string;
    cancel_at_period_end: boolean;
    current_period_end?: string;
  };
  plan?: {
    id: string;
    code: string;
    name: string;
    monthly_price: number;
  };
}

export interface DailyUsage {
  workspace_id: string;
  date: string;
  emails_sent: number;
  ai_generations: number;
  api_requests: number;
  automation_runs: number;
}

export async function getSubscriptionStatus(orgId: string): Promise<SubscriptionStatus> {
  return apiRequest<SubscriptionStatus>(`/billing/subscription?organization_id=${orgId}`);
}

export async function getBillingUsage(workspaceId: string): Promise<DailyUsage> {
  return apiRequest<DailyUsage>(`/billing/usage?workspace_id=${workspaceId}`);
}

export async function createCheckoutSession(payload: {
  organization_id: string;
  plan_code: string;
  billing_interval?: string;
  success_url?: string;
  cancel_url?: string;
}): Promise<{ session_id: string; checkout_url: string; provider: string }> {
  return apiRequest<{ session_id: string; checkout_url: string; provider: string }>('/billing/checkout', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function createBillingPortal(orgId: string): Promise<{ portal_url: string }> {
  return apiRequest<{ portal_url: string }>(`/billing/portal?organization_id=${orgId}`, {
    method: 'POST',
  });
}

export async function changePlan(payload: {
  organization_id: string;
  new_plan_code: string;
  billing_interval?: string;
}): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/billing/change-plan', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function cancelSubscription(orgId: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/billing/cancel?organization_id=${orgId}`, {
    method: 'POST',
  });
}

export async function resumeSubscription(orgId: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/billing/resume?organization_id=${orgId}`, {
    method: 'POST',
  });
}

export async function getPlatformRevenue(): Promise<any> {
  return apiRequest<any>('/platform-admin/revenue');
}

export async function getPlatformSubscriptions(): Promise<any[]> {
  return apiRequest<any[]>('/platform-admin/subscriptions');
}
