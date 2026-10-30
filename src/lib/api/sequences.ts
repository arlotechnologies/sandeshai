/**
 * Sequences API Client  Sandesh AI
 * Typed functions for sequence and step management.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface SequenceStep {
  id: string;
  sequence_id: string;
  order_index: number;
  step_type: string; // EMAIL | WAIT | CONDITION | END
  delay_days: number;
  subject_template: string | null;
  body_template: string | null;
  created_at: string;
}

export interface Sequence {
  id: string;
  campaign_id: string;
  name: string;
  created_at: string;
  steps: SequenceStep[];
}

export interface SequenceCreatePayload {
  campaign_id: string;
  name?: string;
}

export interface StepCreatePayload {
  step_type: string;
  order_index?: number;
  delay_days?: number;
  subject_template?: string;
  body_template?: string;
}

export interface StepUpdatePayload {
  step_type?: string;
  order_index?: number;
  delay_days?: number;
  subject_template?: string;
  body_template?: string;
}

// -- API Functions ----------------------------------------------

export async function getSequences(campaignId: string): Promise<Sequence[]> {
  return apiRequest<Sequence[]>(`/sequences?campaign_id=${campaignId}`);
}

export async function createSequence(payload: SequenceCreatePayload): Promise<Sequence> {
  return apiRequest<Sequence>('/sequences', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function addStep(sequenceId: string, payload: StepCreatePayload): Promise<SequenceStep> {
  return apiRequest<SequenceStep>(`/sequences/${sequenceId}/steps`, {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateStep(
  sequenceId: string,
  stepId: string,
  payload: StepUpdatePayload
): Promise<SequenceStep> {
  return apiRequest<SequenceStep>(`/sequences/${sequenceId}/steps/${stepId}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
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
