/**
 * Smart Lists API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface SmartListItem {
  id: string;
  name: string;
  description?: string;
  rules: Record<string, any>;
}

export interface CreateSmartListPayload {
  workspace_id: string;
  name: string;
  description?: string;
  rules: Record<string, any>;
}

export async function getSmartLists(workspaceId: string): Promise<SmartListItem[]> {
  return apiRequest<SmartListItem[]>(`/smart-lists?workspace_id=${workspaceId}`);
}

export async function createSmartList(payload: CreateSmartListPayload): Promise<SmartListItem> {
  return apiRequest<SmartListItem>('/smart-lists', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getSmartListLeads(listId: string, workspaceId: string): Promise<Array<{ id: string; name: string; email: string; company: string; fit_score: number }>> {
  return apiRequest<Array<{ id: string; name: string; email: string; company: string; fit_score: number }>>(`/smart-lists/${listId}/leads?workspace_id=${workspaceId}`);
}
