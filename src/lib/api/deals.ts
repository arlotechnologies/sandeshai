/**
 * Deals (CRM) API Client  Sandesh AI
 * Typed functions for deal management and pipeline stages.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface PipelineStage {
  id: string;
  workspace_id: string;
  name: string;
  order_index: number;
  deals_count: number;
  total_value: number;
}

export interface Deal {
  id: string;
  workspace_id: string;
  lead_id: string;
  stage_id: string;
  lead_name: string | null;
  lead_email: string | null;
  lead_company: string | null;
  stage_name: string | null;
  title: string;
  value: number;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface DealCreatePayload {
  workspace_id: string;
  lead_id: string;
  stage_id: string;
  title: string;
  value?: number;
  notes?: string;
}

export interface DealUpdatePayload {
  title?: string;
  value?: number;
  stage_id?: string;
  notes?: string;
}

export interface StageCreatePayload {
  workspace_id: string;
  name: string;
  order_index?: number;
}

// -- Deal CRUD --------------------------------------------------

export async function getDeals(workspaceId: string): Promise<Deal[]> {
  const res = await apiRequest<Deal[] | { items: Deal[] }>(`/deals?workspace_id=${workspaceId}`);
  return Array.isArray(res) ? res : (res.items || []);
}

export async function createDeal(payload: DealCreatePayload): Promise<Deal> {
  return apiRequest<Deal>('/deals', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateDeal(id: string, payload: DealUpdatePayload, workspaceId?: string): Promise<Deal> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<Deal>(`/deals/${id}${qs}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteDeal(id: string, workspaceId?: string): Promise<void> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  await apiRequest<void>(`/deals/${id}${qs}`, { method: 'DELETE' });
}

export async function moveDealStage(id: string, stageId: string, workspaceId?: string): Promise<Deal> {
  const qs = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<Deal>(`/deals/${id}/stage${qs}`, {
    method: 'PATCH',
    body: JSON.stringify({ stage_id: stageId }),
  });
}

// -- Pipeline Stages --------------------------------------------

export async function getPipelineStages(workspaceId: string): Promise<PipelineStage[]> {
  return apiRequest<PipelineStage[]>(`/pipeline/stages?workspace_id=${workspaceId}`);
}

export async function createPipelineStage(payload: StageCreatePayload): Promise<PipelineStage> {
  return apiRequest<PipelineStage>('/pipeline/stages', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function seedPipelineStages(workspaceId: string): Promise<PipelineStage[]> {
  return apiRequest<PipelineStage[]>(`/pipeline/seed?workspace_id=${workspaceId}`, {
    method: 'POST',
  });
}
