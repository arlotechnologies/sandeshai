/**
 * Email Templates API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface EmailTemplateItem {
  id: string;
  name: string;
  category: string;
  subject: string;
  body: string;
  tone: string;
  is_system: boolean;
}

export interface CreateTemplatePayload {
  workspace_id: string;
  name: string;
  category?: string;
  subject: string;
  body: string;
  tone?: string;
}

export async function getEmailTemplates(workspaceId?: string): Promise<EmailTemplateItem[]> {
  const query = workspaceId ? `?workspace_id=${workspaceId}` : '';
  return apiRequest<EmailTemplateItem[]>(`/templates${query}`);
}

export async function createEmailTemplate(payload: CreateTemplatePayload): Promise<{ id: string; name: string }> {
  return apiRequest<{ id: string; name: string }>('/templates', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function generateAiTemplate(objective: string, audience: string, tone?: string): Promise<{ subject: string; body: string; recommended_category: string; recommended_tone: string }> {
  return apiRequest<{ subject: string; body: string; recommended_category: string; recommended_tone: string }>('/templates/generate-ai', {
    method: 'POST',
    body: JSON.stringify({ objective, audience, tone }),
  });
}

export async function updateEmailTemplate(id: string, payload: Partial<CreateTemplatePayload>): Promise<EmailTemplateItem> {
  return apiRequest<EmailTemplateItem>(`/templates/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteEmailTemplate(id: string): Promise<void> {
  return apiRequest<void>(`/templates/${id}`, { method: 'DELETE' });
}

export async function previewEmailTemplate(id: string, variables: Record<string, string>): Promise<{ subject: string; body: string }> {
  return apiRequest<{ subject: string; body: string }>(`/templates/${id}/preview`, {
    method: 'POST',
    body: JSON.stringify({ variables }),
  });
}
