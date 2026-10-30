/**
 * Lead Enrichment & Duplicate Merger API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface LeadDuplicateMatch {
  primary_lead: { id: string; name: string; email: string };
  duplicate_lead: { id: string; name: string; email: string };
  match_signal: string;
}

export interface MergeLeadsPayload {
  workspace_id: string;
  primary_lead_id: string;
  duplicate_lead_id: string;
}

export async function getWorkspaceDuplicates(workspaceId: string): Promise<LeadDuplicateMatch[]> {
  return apiRequest<LeadDuplicateMatch[]>(`/enrichment/duplicates?workspace_id=${workspaceId}`);
}

export async function mergeDuplicateLeads(payload: MergeLeadsPayload): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/enrichment/merge', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}
