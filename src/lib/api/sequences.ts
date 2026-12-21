/**
 * Sequences API Client  Sandesh AI
 * Typed functions for sequence and step management.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface SequenceStep {
  id: string;
  sequence_id?: string;
  order_index: number;
  step_type: string; // EMAIL | WAIT | CONDITION | END
  delay_value: number;
  delay_unit: string;
  delay_days: number;
  subject_template: string | null;
  body_template: string | null;
  created_at?: string;
}

export interface Sequence {
  id: string;
  workspace_id?: string;
  campaign_id: string | null;
  name: string;
  description?: string | null;
  created_at?: string;
  steps: SequenceStep[];
}

export interface SequenceCreatePayload {
  workspace_id: string;
  campaign_id?: string | null;
  name: string;
  description?: string;
}

export interface StepCreatePayload {
  step_type: string;
  order_index?: number;
  delay_value?: number;
  delay_unit?: string;
  delay_days?: number;
  subject_template?: string;
  body_template?: string;
}

export interface StepUpdatePayload {
  step_type?: string;
  order_index?: number;
  delay_value?: number;
  delay_unit?: string;
  delay_days?: number;
  subject_template?: string;
  body_template?: string;
}

// -- API Functions ----------------------------------------------

export async function getSequences(campaignId?: string, workspaceId?: string): Promise<Sequence[]> {
  const qs = new URLSearchParams();
  if (campaignId) qs.set('campaign_id', campaignId);
  if (workspaceId) qs.set('workspace_id', workspaceId);
  return apiRequest<Sequence[]>(`/sequences?${qs.toString()}`);
}

export async function createSequence(payload: SequenceCreatePayload): Promise<Sequence> {
  return apiRequest<Sequence>('/sequences', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function deleteSequence(sequenceId: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/sequences/${sequenceId}`, {
    method: 'DELETE',
  });
}

export async function addStep(sequenceId: string, payload: StepCreatePayload): Promise<SequenceStep> {
  const body = {
    ...payload,
    delay_value: payload.delay_value ?? payload.delay_days ?? 1,
    delay_unit: payload.delay_unit ?? 'DAYS',
  };
  return apiRequest<SequenceStep>(`/sequences/${sequenceId}/steps`, {
    method: 'POST',
    body: JSON.stringify(body),
  });
}

export async function updateStep(
  sequenceId: string,
  stepId: string,
  payload: StepUpdatePayload
): Promise<SequenceStep> {
  const body = {
    ...payload,
    ...(payload.delay_days !== undefined && payload.delay_value === undefined ? { delay_value: payload.delay_days } : {}),
  };
  return apiRequest<SequenceStep>(`/sequences/${sequenceId}/steps/${stepId}`, {
    method: 'PATCH',
    body: JSON.stringify(body),
  });
}

export async function deleteStep(
  sequenceId: string,
  stepId: string
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/sequences/${sequenceId}/steps/${stepId}`, {
    method: 'DELETE',
  });
}

export async function reorderSteps(
  sequenceId: string,
  stepIds: string[]
): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/sequences/${sequenceId}/reorder`, {
    method: 'PATCH',
    body: JSON.stringify({ step_ids: stepIds }),
  });
}
