/**
 * Outreach Settings & Emergency Control API Client  Sandesh AI.
 */

import { apiRequest } from './client';

export interface OutreachSettings {
  id: string;
  workspace_id: string;
  sender_name: string;
  business_address: string;
  default_signature: string;
  unsubscribe_text: string;
  emergency_paused: boolean;
}

export async function getOutreachSettings(workspaceId: string): Promise<OutreachSettings> {
  return apiRequest<OutreachSettings>(`/outreach/settings?workspace_id=${workspaceId}`);
}

export async function updateOutreachSettings(
  payload: OutreachSettings
): Promise<{ message: string; emergency_paused: boolean }> {
  return apiRequest('/outreach/settings', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function emergencyPauseOutreach(workspaceId: string): Promise<{ emergency_paused: boolean; message: string }> {
  return apiRequest(`/outreach/pause?workspace_id=${workspaceId}`, { method: 'POST' });
}

export async function emergencyResumeOutreach(workspaceId: string): Promise<{ emergency_paused: boolean; message: string }> {
  return apiRequest(`/outreach/resume?workspace_id=${workspaceId}`, { method: 'POST' });
}
