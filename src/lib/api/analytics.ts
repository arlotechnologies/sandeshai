/**
 * Analytics API Client  Sandesh AI
 * Typed functions for outreach analytics and reporting.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface AnalyticsSummary {
  total_leads: number;
  total_companies: number;
  active_campaigns: number;
  total_emails_sent: number;
  total_replies: number;
  total_interested: number;
  total_bounced: number;
  delivery_rate: number;
  reply_rate: number;
  interest_rate: number;
  bounce_rate: number;
  total_deals: number;
  pipeline_value: number;
}

export interface CampaignAnalytics {
  campaign_id: string;
  campaign_name: string;
  status: string;
  recipients_count: number;
  sent_count: number;
  replies_count: number;
  interested_count: number;
  bounced_count: number;
  reply_rate: number;
  interest_rate: number;
}

export interface TimelineDataPoint {
  date: string;
  emails_sent: number;
  replies: number;
  bounced: number;
}

export interface AnalyticsTimeline {
  period: string; // '7d' | '30d' | '90d'
  data: TimelineDataPoint[];
}

// -- API Functions ----------------------------------------------

export async function getAnalyticsSummary(workspaceId: string): Promise<AnalyticsSummary> {
  return apiRequest<AnalyticsSummary>(`/analytics/summary?workspace_id=${workspaceId}`);
}

export async function getCampaignAnalytics(workspaceId: string): Promise<CampaignAnalytics[]> {
  return apiRequest<CampaignAnalytics[]>(`/analytics/campaigns?workspace_id=${workspaceId}`);
}

export async function getAnalyticsTimeline(
  workspaceId: string,
  period: '7d' | '30d' | '90d' = '30d'
): Promise<AnalyticsTimeline> {
  return apiRequest<AnalyticsTimeline>(
    `/analytics/timeline?workspace_id=${workspaceId}&period=${period}`
  );
}
