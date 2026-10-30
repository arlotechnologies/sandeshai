/**
 * Advanced Analytics Suite API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface AnalyticsOverview {
  workspace_id: string;
  funnel: {
    total_leads: number;
    contacted: number;
    replied: number;
    interested: number;
    meetings: number;
    won_deals: number;
  };
  rates: {
    reply_rate_percent: number;
    positive_reply_rate_percent: number;
    conversion_rate_percent: number;
  };
}

export interface CampaignAnalyticsItem {
  id: string;
  name: string;
  status: string;
  leads_count: number;
  sent_count: number;
  reply_count: number;
  reply_rate: string;
}

export interface CrmAnalyticsOverview {
  workspace_id: string;
  total_deals: number;
  pipeline_value_formatted: string;
  stage_distribution: Record<string, number>;
}

export async function getAnalyticsOverview(workspaceId: string): Promise<AnalyticsOverview> {
  return apiRequest<AnalyticsOverview>(`/analytics-advanced/overview?workspace_id=${workspaceId}`);
}

export async function getCampaignsAnalytics(workspaceId: string): Promise<CampaignAnalyticsItem[]> {
  return apiRequest<CampaignAnalyticsItem[]>(`/analytics-advanced/campaigns?workspace_id=${workspaceId}`);
}

export async function getCrmAnalytics(workspaceId: string): Promise<CrmAnalyticsOverview> {
  return apiRequest<CrmAnalyticsOverview>(`/analytics-advanced/crm?workspace_id=${workspaceId}`);
}
