/**
 * Platform Operator Admin Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface PlatformOverview {
  metrics: {
    total_users: number;
    total_organizations: number;
    total_workspaces: number;
    total_leads: number;
    total_campaigns: number;
    total_mailboxes: number;
    total_domain_events: number;
  };
  system_status: string;
}

export interface PlatformOrg {
  id: string;
  name: string;
  slug: string;
  status: string;
  outreach_safety_state: string;
  created_at: string;
}

export async function getPlatformOverview(): Promise<PlatformOverview> {
  return apiRequest<PlatformOverview>('/platform-admin/overview');
}

export async function getPlatformOrgs(search?: string): Promise<PlatformOrg[]> {
  const query = search ? `?search=${encodeURIComponent(search)}` : '';
  return apiRequest<PlatformOrg[]>(`/platform-admin/organizations${query}`);
}

export async function suspendOrganization(orgId: string): Promise<any> {
  return apiRequest<any>(`/platform-admin/organizations/${orgId}/suspend`, { method: 'POST' });
}

export async function restoreOrganization(orgId: string): Promise<any> {
  return apiRequest<any>(`/platform-admin/organizations/${orgId}/restore`, { method: 'POST' });
}

export async function getPlatformSystemHealth(): Promise<any> {
  return apiRequest<any>('/platform-admin/system');
}

export async function getPlatformReadiness(): Promise<any> {
  return apiRequest<any>('/platform-admin/readiness');
}

export async function getPlatformAlerts(): Promise<any[]> {
  return apiRequest<any[]>('/platform-admin/alerts');
}

export async function toggleEmergencyPlatformStop(pauseAll: boolean): Promise<any> {
  return apiRequest<any>('/platform-admin/emergency-pause-toggle', {
    method: 'POST',
    body: JSON.stringify({ pause_all_outbound: pauseAll }),
  });
}
