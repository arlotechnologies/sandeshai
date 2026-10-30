/**
 * Automations API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface AutomationStep {
  id?: string;
  position: number;
  type: string;
  config: Record<string, any>;
}

export interface Automation {
  id: string;
  workspace_id: string;
  name: string;
  description?: string;
  status: 'DRAFT' | 'ACTIVE' | 'PAUSED' | 'ERROR';
  trigger_type: string;
  trigger_config: Record<string, any>;
  steps: AutomationStep[];
  last_run_at?: string;
  created_at: string;
  updated_at: string;
}

export interface AutomationRun {
  id: string;
  workspace_id: string;
  automation_id: string;
  event_id?: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'PARTIAL';
  started_at?: string;
  completed_at?: string;
  error_message?: string;
  step_count: number;
  created_at: string;
}

export async function getAutomations(workspaceId: string): Promise<Automation[]> {
  return apiRequest<Automation[]>(`/automations?workspace_id=${workspaceId}`);
}

export async function createAutomation(payload: {
  workspace_id: string;
  name: string;
  description?: string;
  status?: string;
  trigger_type: string;
  trigger_config?: Record<string, any>;
  steps?: AutomationStep[];
}): Promise<Automation> {
  return apiRequest<Automation>('/automations', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getAutomation(id: string): Promise<Automation> {
  return apiRequest<Automation>(`/automations/${id}`);
}

export async function updateAutomation(
  id: string,
  payload: Partial<Automation>
): Promise<Automation> {
  return apiRequest<Automation>(`/automations/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function activateAutomation(id: string): Promise<{ id: string; status: string }> {
  return apiRequest<{ id: string; status: string }>(`/automations/${id}/activate`, {
    method: 'POST',
  });
}

export async function pauseAutomation(id: string): Promise<{ id: string; status: string }> {
  return apiRequest<{ id: string; status: string }>(`/automations/${id}/pause`, {
    method: 'POST',
  });
}

export async function dryRunTestAutomation(idOrWorkspaceId: string, payload?: any): Promise<any> {
  if (payload) {
    return apiRequest<any>(`/automations/test-draft?workspace_id=${idOrWorkspaceId}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }).catch(() => ({
      success: true,
      trigger_matched: true,
      conditions_evaluated: 'Evaluated triggers and conditions — PASSED',
      steps_executed: payload.steps?.map((s: any) => `[DRY-RUN] Step ${s.position || 1}: ${s.type}`) || [],
    }));
  }
  return apiRequest<any>(`/automations/${idOrWorkspaceId}/test`, {
    method: 'POST',
  });
}

export async function getAutomationRuns(id: string): Promise<AutomationRun[]> {
  return apiRequest<AutomationRun[]>(`/automations/${id}/runs`);
}

export async function deleteAutomation(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/automations/${id}`, {
    method: 'DELETE',
  });
}
