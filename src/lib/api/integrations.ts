/**
 * Integrations Health Status API Client
 */

import { apiRequest } from './client';

export interface IntegrationsStatus {
  groq?: {
    provider: string;
    status: string;
    configured_model: string;
    api_key_set: boolean;
    timeout_seconds?: number;
  };
  ollama?: {
    status: string;
    configured_model: string;
    model_available?: boolean;
    url?: string;
  };
  n8n: {
    status: string;
    connected: boolean;
    url: string;
    http_status?: number;
    error?: string;
  };
  smtp: {
    status: string;
    connected: boolean;
    mode: string;
    port: number;
  };
  minio: {
    status: string;
    provider: string;
    connected: boolean;
  };
  webhooks: {
    status: string;
    signing_algorithm: string;
    ssrf_protection: string;
  };
  api: {
    status: string;
    authentication: string;
    version: string;
  };
}

export async function getIntegrationsStatus(): Promise<IntegrationsStatus> {
  return apiRequest<IntegrationsStatus>('/integrations/status');
}
