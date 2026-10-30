/**
 * Webhooks API Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface WebhookEndpoint {
  id: string;
  workspace_id: string;
  name: string;
  url: string;
  status: string;
  signing_secret?: string; // Present only on creation
  events_subscribed: string[];
  created_at: string;
  updated_at: string;
}

export async function getWebhooks(workspaceId: string): Promise<WebhookEndpoint[]> {
  return apiRequest<WebhookEndpoint[]>(`/webhooks?workspace_id=${workspaceId}`);
}

export async function createWebhook(payload: {
  workspace_id: string;
  name: string;
  url: string;
  events_subscribed?: string[];
}): Promise<WebhookEndpoint> {
  return apiRequest<WebhookEndpoint>('/webhooks', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function testWebhook(id: string): Promise<{
  success: boolean;
  http_status: number;
  response_body: string;
  endpoint_url: string;
}> {
  return apiRequest<{
    success: boolean;
    http_status: number;
    response_body: string;
    endpoint_url: string;
  }>(`/webhooks/${id}/test`, {
    method: 'POST',
  });
}

export async function deleteWebhook(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/webhooks/${id}`, {
    method: 'DELETE',
  });
}
