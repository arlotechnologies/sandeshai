/**
 * Suppression List API Client  Sandesh AI.
 */

import { apiRequest } from './client';

export interface SuppressionEntry {
  id: string;
  workspace_id: string;
  email: string;
  reason: string;
  source: string;
  created_at: string;
}

export async function getSuppressions(workspaceId: string): Promise<SuppressionEntry[]> {
  return apiRequest<SuppressionEntry[]>(`/suppressions?workspace_id=${workspaceId}`);
}

export async function addSuppression(
  workspaceId: string,
  email: string,
  reason: string = 'MANUAL'
): Promise<SuppressionEntry> {
  return apiRequest<SuppressionEntry>('/suppressions', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, email, reason }),
  });
}

export async function deleteSuppression(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/suppressions/${id}`, { method: 'DELETE' });
}
