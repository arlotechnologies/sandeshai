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
    tool_calls: Array<{ tool: string; workspace_id: string; data: any }>;
  };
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
