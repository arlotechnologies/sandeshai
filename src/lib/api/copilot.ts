/**
 * AI Copilot API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface CopilotChatPayload {
  workspace_id: string;
  prompt: string;
  session_id?: string;
  entity_type?: string;
  entity_id?: string;
}

export interface CopilotChatResponse {
  session_id: string;
  response: {
    role: string;
    content: string;
    tool_calls: CopilotToolCall[];
    pending_actions?: CopilotPendingAction[];
    mode?: 'agent' | 'fallback' | 'timeout' | 'error';
  };
}

export interface CopilotToolCall {
  tool: string;
  ok?: boolean;
  summary?: string;
  args?: Record<string, unknown>;
}

export interface CopilotPendingAction {
  token: string;
  type: string;
  label: string;
}

export interface CopilotSession {
  id: string;
  title: string;
  created_at: string;
}

export async function sendCopilotMessage(payload: CopilotChatPayload): Promise<CopilotChatResponse> {
  return apiRequest<CopilotChatResponse>('/copilot/chat', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function getCopilotSessions(workspaceId: string): Promise<CopilotSession[]> {
  return apiRequest<CopilotSession[]>(`/copilot/sessions?workspace_id=${workspaceId}`);
}

export async function confirmCopilotAction(workspaceId: string, token: string): Promise<{ status: string; result: unknown }> {
  return apiRequest('/copilot/actions/confirm', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId, token }),
  });
}
