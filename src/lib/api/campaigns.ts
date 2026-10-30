/**
 * Campaigns API Client  Sandesh AI
 * Typed functions for campaign wizard, validation, lifecycle, and preview.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface Campaign {
  id: string;
  workspace_id: string;
  mailbox_id: string | null;
  name: string;
  description?: string;
  status: string; // DRAFT | SCHEDULED | ACTIVE | PAUSED | COMPLETED | CANCELLED
  recipients_count: number;
  sent_count: number;
  replies_count: number;
  interested_count: number;
  bounced_count: number;
  daily_limit?: number;
  sending_days?: string[];
  created_at: string;
}

export interface CampaignDetail extends Campaign {
  activities?: CampaignActivity[];
  sequence?: {
    steps?: Array<{
      id: string;
      order_index: number;
      step_type: string;
      delay_days?: number;
      subject_template?: string;
      body_template?: string;
    }>;
  };
}

export interface CampaignActivity {
  id: string;
  type: string;
  description: string;
  created_at: string;
}

export interface CampaignValidationResult {
  ready: boolean;
  blockers: string[];
  warnings: string[];
}

export interface CampaignPreviewResult {
  to: string;
  lead_name: string;
  company_name: string;
  subject: string;
  body: string;
}

export interface CampaignWizardPayload {
  workspace_id: string;
  name: string;
  description?: string;
  mailbox_id?: string;
  icp_id?: string;
  timezone?: string;
  sending_days?: string[];
  sending_window_start?: string;
  sending_window_end?: string;
  daily_limit?: number;
  lead_ids?: string[];
}

// -- API Functions ----------------------------------------------

export async function getCampaigns(workspaceId: string): Promise<Campaign[]> {
  return apiRequest<Campaign[]>(`/campaigns?workspace_id=${workspaceId}`);
}

export async function getCampaign(id: string): Promise<Campaign> {
  return apiRequest<Campaign>(`/campaigns/${id}`);
}

export async function createCampaign(payload: CampaignWizardPayload | { workspace_id: string; name: string; description?: string; daily_limit?: number }): Promise<Campaign> {
  return apiRequest<Campaign>('/campaigns', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function createCampaignWizard(payload: CampaignWizardPayload): Promise<Campaign> {
  return createCampaign(payload);
}

export async function validateCampaign(id: string): Promise<CampaignValidationResult> {
  return apiRequest<CampaignValidationResult>(`/campaigns/${id}/validate`, { method: 'POST' });
}

export async function startCampaign(id: string): Promise<{ status: string; message: string }> {
  return apiRequest(`/campaigns/${id}/start`, { method: 'POST' });
}

export async function pauseCampaign(id: string): Promise<{ status: string; message: string }> {
  return apiRequest(`/campaigns/${id}/pause`, { method: 'POST' });
}

export async function previewCampaignEmail(id: string, leadId: string): Promise<CampaignPreviewResult> {
  return apiRequest<CampaignPreviewResult>(`/campaigns/${id}/preview`, {
    method: 'POST',
    body: JSON.stringify({ lead_id: leadId }),
  });
}
