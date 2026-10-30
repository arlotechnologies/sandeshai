/**
 * Workspaces API Client  Sandesh AI
 * Typed functions for workspace management endpoints.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface Workspace {
  id: string;
  organization_id: string;
  name: string;
  slug: string | null;
  description: string | null;
  created_at: string;
}

export interface WorkspaceCreatePayload {
  organization_id: string;
  name: string;
  description?: string;
}

// -- API Functions ----------------------------------------------

export async function getWorkspaces(organizationId: string): Promise<Workspace[]> {
  return apiRequest<Workspace[]>(`/workspaces?organization_id=${organizationId}`);
}

export async function getWorkspace(id: string): Promise<Workspace> {
  return apiRequest<Workspace>(`/workspaces/${id}`);
}

export async function createWorkspace(payload: WorkspaceCreatePayload): Promise<Workspace> {
  return apiRequest<Workspace>('/workspaces', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateWorkspace(
  id: string,
  payload: Partial<Omit<WorkspaceCreatePayload, 'organization_id'>>
): Promise<Workspace> {
  return apiRequest<Workspace>(`/workspaces/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteWorkspace(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/workspaces/${id}`, { method: 'DELETE' });
}
