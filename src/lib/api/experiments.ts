/**
 * A/B Testing Experiments API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface CreateExperimentPayload {
  workspace_id: string;
  campaign_id: string;
  name: string;
  variant_a_subject: string;
  variant_a_body: string;
  variant_b_subject: string;
  variant_b_body: string;
}

export interface ExperimentItem {
  id: string;
  name: string;
  status: string;
  confidence_label: string;
  reasoning: string;
  variants_count: number;
}

export async function createExperiment(payload: CreateExperimentPayload): Promise<{ experiment_id: string; name: string; status: string }> {
  return apiRequest<{ experiment_id: string; name: string; status: string }>('/experiments', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getExperiments(workspaceId: string): Promise<ExperimentItem[]> {
  return apiRequest<ExperimentItem[]>(`/experiments?workspace_id=${workspaceId}`);
}

export async function generateAiVariant(subject: string, body: string): Promise<{ subject_template: string; body_template: string }> {
  return apiRequest<{ subject_template: string; body_template: string }>('/experiments/generate-variant', {
    method: 'POST',
    body: JSON.stringify({ subject, body }),
  });
}
