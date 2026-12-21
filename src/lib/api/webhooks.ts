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

export interface WebhookDeliveryLog {
  id: string;
  event_type: string | null;
  status: string;
  http_status: number | null;
  attempt_count: number;
  last_error: string | null;
  last_attempt_at: string | null;
  next_retry_at: string | null;
  created_at: string | null;
  payload: Record<string, unknown> | null;
}

export async function updateWebhook(id: string, payload: {
  name?: string;
  url?: string;
  status?: 'ACTIVE' | 'PAUSED';
  events_subscribed?: string[];
}): Promise<WebhookEndpoint> {
  return apiRequest<WebhookEndpoint>(`/webhooks/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function getWebhookDeliveries(id: string, limit = 50): Promise<WebhookDeliveryLog[]> {
  return apiRequest<WebhookDeliveryLog[]>(`/webhooks/${id}/deliveries?limit=${limit}`);
}

export async function replayWebhookDelivery(deliveryId: string): Promise<{ id: string; status: string; message: string }> {
  return apiRequest<{ id: string; status: string; message: string }>(`/webhooks/deliveries/${deliveryId}/replay`, {
    method: 'POST',
  });
}

export async function deleteWebhook(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/webhooks/${id}`, {
    method: 'DELETE',
  });
}
