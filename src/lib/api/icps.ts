/**
 * ICP Profiles API Client  Sandesh AI.
 */

import { apiRequest } from './client';

export interface ICPProfile {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  target_industries: string[];
  target_locations: string[];
  target_company_sizes: string[];
  target_job_titles: string[];
  target_departments: string[];
  target_seniority: string[];
  keywords: string[];
  exclusions: string[];
  pain_points: string[];
  value_propositions: string[];
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ICPCreatePayload {
  workspace_id: string;
  name: string;
  description?: string;
  target_industries?: string[];
  target_locations?: string[];
  target_company_sizes?: string[];
  target_job_titles?: string[];
  target_departments?: string[];
  target_seniority?: string[];
  keywords?: string[];
  exclusions?: string[];
  pain_points?: string[];
  value_propositions?: string[];
  status?: string;
}

export interface ICPDraftResult {
  name: string;
  description: string;
  target_industries: string[];
  target_locations: string[];
  target_company_sizes: string[];
  target_job_titles: string[];
  target_departments: string[];
  target_seniority: string[];
  keywords: string[];
  exclusions: string[];
  pain_points: string[];
  value_propositions: string[];
}

export async function getICPs(workspaceId: string): Promise<ICPProfile[]> {
  return apiRequest<ICPProfile[]>(`/icps?workspace_id=${workspaceId}`);
}

export async function getICP(id: string): Promise<ICPProfile> {
  return apiRequest<ICPProfile>(`/icps/${id}`);
}

export async function createICP(payload: ICPCreatePayload): Promise<ICPProfile> {
  return apiRequest<ICPProfile>('/icps', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateICP(id: string, payload: Partial<ICPCreatePayload>): Promise<ICPProfile> {
  return apiRequest<ICPProfile>(`/icps/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteICP(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/icps/${id}`, { method: 'DELETE' });
}

export async function generateICPDraft(workspaceId: string, description: string): Promise<ICPDraftResult> {
  return apiRequest<ICPDraftResult>('/icps/generate', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, description }),
  });
}
