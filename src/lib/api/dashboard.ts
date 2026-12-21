/**
 * Dashboard API Client — Sandesh AI
 * Typed functions for live workspace dashboard summary and metrics.
 */

import { apiRequest } from './client';

export interface ActivityItem {
  id: string;
  type: string;
  title: string;
  description: string;
  time: string;
  created_at: string;
}

export interface RecommendationItem {
  type: string;
  priority: 'CRITICAL' | 'HIGH' | 'MEDIUM' | 'LOW';
  title: string;
  description: string;
  cta?: string;
  link?: string;
}

export interface VolumeItem {
  day: string;
  date: string;
  sent: number;
  replied: number;
}

export interface DashboardSummary {
  user_first_name: string;
  workspace_name: string;
  organization_name: string;
  total_leads: number;
  qualified_leads: number;
  active_campaigns: number;
  total_campaigns: number;
  total_emails_sent: number;
  today_emails_sent: number;
  total_replies: number;
  unread_emails: number;
  priority_emails: number;
  interested_prospects: number;
  meetings_requested: number;
  pending_followups: number;
  open_opportunities: number;
  pipeline_value: number;
  deliverability_rate: number;
  reply_rate: number;
  bounce_rate: number;
  recent_activities: ActivityItem[];
  ai_recommendations: RecommendationItem[];
  weekly_volume: VolumeItem[];
  reply_sentiment: {
    positive?: number;
    neutral?: number;
    negative?: number;
  };
}

export async function getDashboardSummary(workspaceId?: string, days?: number): Promise<DashboardSummary> {
  const qs = new URLSearchParams();
  if (workspaceId) qs.set('workspace_id', workspaceId);
  if (days) qs.set('days', String(days));
  const q = qs.toString();
  return apiRequest<DashboardSummary>(q ? `/dashboard/summary?${q}` : '/dashboard/summary');
}
