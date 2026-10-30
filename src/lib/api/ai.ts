/**
 * AI Engine API Client  Sandesh AI.
 */

import { apiRequest } from './client';

export interface AIHealth {
  provider: string;
  status: 'HEALTHY' | 'DEGRADED' | 'UNAVAILABLE';
  configured_model: string;
  model_available: boolean;
  available_models: string[];
  url?: string;
  error?: string;
}

export interface AIInsights {
  fit_distribution: {
    excellent_fit: number;
    good_fit: number;
    medium_fit: number;
    low_fit: number;
    total_analyzed: number;
  };
  top_prospects: Array<{
    id: string;
    name: string;
    job_title: string;
    company_name: string;
    final_score: number;
    recommended_angle: string;
  }>;
  active_icp_count: number;
  total_generations: number;
}

export interface BusinessOffering {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  value_proposition: string | null;
  target_problems: string[];
  key_benefits: string[];
  proof_points: string[];
  cta_preferences: string[];
  created_at: string;
  updated_at: string;
}

export async function getAIHealth(): Promise<AIHealth> {
  return apiRequest<AIHealth>('/ai/health');
}

export async function getAIInsights(workspaceId: string): Promise<AIInsights> {
  return apiRequest<AIInsights>(`/ai/insights?workspace_id=${workspaceId}`);
}

export async function getBusinessOffering(workspaceId: string): Promise<BusinessOffering> {
  return apiRequest<BusinessOffering>(`/settings/business?workspace_id=${workspaceId}`);
}

export async function updateBusinessOffering(
  payload: Partial<BusinessOffering> & { workspace_id: string; name: string }
): Promise<BusinessOffering> {
  return apiRequest<BusinessOffering>('/settings/business', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}
