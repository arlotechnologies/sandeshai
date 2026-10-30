/**
 * API Keys Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface APIKey {
  id: string;
  workspace_id: string;
  name: string;
  key_prefix: string;
  raw_key?: string; // Present ONCE upon creation
  permissions: string[];
  last_used_at?: string;
  expires_at?: string;
  created_at: string;
  warning?: string;
}

export async function getAPIKeys(workspaceId: string): Promise<APIKey[]> {
  return apiRequest<APIKey[]>(`/api-keys?workspace_id=${workspaceId}`);
}

export async function createAPIKey(payload: {
  workspace_id: string;
  name: string;
  permissions: string[];
  expires_in_days?: number;
}): Promise<APIKey> {
  return apiRequest<APIKey>('/api-keys', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function revokeAPIKey(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/api-keys/${id}`, {
    method: 'DELETE',
  });
}
