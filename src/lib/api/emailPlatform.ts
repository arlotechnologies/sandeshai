/** Sending domains, email logs and AI reply agent API client. */
import { apiRequest } from './client';

export interface DnsRecord { type: string; host: string; value: string; purpose?: string; name?: string; status?: string; verified?: boolean; [k: string]: unknown }
export interface SendingDomain {
  id: string; workspace_id: string; name: string; status: string;
  spf_verified: boolean; dkim_verified: boolean; dmarc_verified: boolean;
  daily_limit: number | null; transport: 'relay' | 'direct';
  warmup_started_at: string | null; warmup_day: number | null; effective_daily_cap: number | null;
  last_checked_at: string | null; verified_at: string | null; records: DnsRecord[] | Record<string, unknown>;
}
export interface ReadinessCheck { name: string; ok: boolean; detail: string }
export interface EmailLog {
  id: string; to_email: string; from_email: string; subject: string; status: string; category: string | null; priority: number | null;
  open_count: number; click_count: number; failure_code: string | null; failure_message: string | null; attempt_count: number;
  sent_at: string | null; created_at: string | null;
}
export interface EmailStats {
  days: number; by_status: Record<string, number>; events: Record<string, number>; attempted: number;
  bounce_rate: number; complaint_rate: number; open_rate: number; click_rate: number; queued: number; failed: number;
}
export interface AgentPolicy {
  mode: 'OFF' | 'APPROVAL' | 'AUTO'; auto_intents: string[]; min_confidence: number; max_auto_per_day: number;
  always_escalate_keywords: string[]; company_context: string; tone: string;
}
export interface ReplyDraft {
  id: string; to_email: string; subject: string; body: string; intent: string | null; confidence: number | null; status: string;
  reason: string | null; auto_sent: boolean; delivery_status: string | null; created_at: string | null;
}

const post = <T>(url: string, body?: unknown) => apiRequest<T>(url, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) });

export const listDomains = (ws: string) => apiRequest<SendingDomain[]>(`/domains?workspace_id=${ws}`);
export const addDomain = (workspace_id: string, name: string) => post<SendingDomain>('/domains', { workspace_id, name });
export const verifyDomain = (id: string) => post<SendingDomain>(`/domains/${id}/verify`);
export const deleteDomain = (id: string) => apiRequest<void>(`/domains/${id}`, { method: 'DELETE' });
export const rotateDomainDkim = (id: string) => post<SendingDomain>(`/domains/${id}/rotate-dkim`);
export const updateDomain = (id: string, body: { transport?: string; daily_limit?: number; warmup?: boolean }) =>
  apiRequest<SendingDomain>(`/domains/${id}`, { method: 'PATCH', body: JSON.stringify(body) });
export const directReadiness = () => apiRequest<{ ready: boolean; checks: ReadinessCheck[] }>('/domains/readiness/direct');

export const listEmailLogs = (ws: string, p: { status?: string; q?: string; limit?: number; offset?: number } = {}) => {
  const qs = new URLSearchParams({ workspace_id: ws });
  Object.entries(p).forEach(([k, v]) => v !== undefined && v !== '' && qs.set(k, String(v)));
  return apiRequest<EmailLog[]>(`/email-logs?${qs}`);
};
export const emailStats = (ws: string, days = 7) => apiRequest<EmailStats>(`/email-logs/stats?workspace_id=${ws}&days=${days}`);
export const emailEvents = (id: string) => apiRequest<{ type: string; created_at: string; data: Record<string, unknown> }[]>(`/email-logs/${id}/events`);
export const cancelEmailLog = (id: string) => post<EmailLog>(`/email-logs/${id}/cancel`);
export const resendEmailLog = (id: string) => post<EmailLog>(`/email-logs/${id}/resend`);

export interface AudienceItem {
  id: string; workspace_id: string; name: string; description: string | null;
  contact_count: number; unsubscribed_count: number; created_at: string | null;
}
export interface AudienceContact {
  id: string; audience_id: string; email: string; first_name: string | null; last_name: string | null;
  unsubscribed: boolean; properties: Record<string, unknown>; created_at: string | null; updated_at: string | null;
}
export const listAudiences = (ws: string) => apiRequest<AudienceItem[]>(`/audiences?workspace_id=${ws}`);
export const createAudience = (body: { workspace_id: string; name: string; description?: string }) => post<AudienceItem>('/audiences', body);
export const deleteAudience = (id: string, ws: string) => apiRequest<void>(`/audiences/${id}?workspace_id=${ws}`, { method: 'DELETE' });
export const listAudienceContacts = (audienceId: string, ws: string, q?: string) => {
  const qs = new URLSearchParams({ workspace_id: ws });
  if (q) qs.set('q', q);
  return apiRequest<AudienceContact[]>(`/audiences/${audienceId}/contacts?${qs}`);
};
export const upsertAudienceContact = (audienceId: string, ws: string, body: { email: string; first_name?: string; last_name?: string; unsubscribed?: boolean; properties?: Record<string, unknown> }) =>
  post<AudienceContact>(`/audiences/${audienceId}/contacts?workspace_id=${ws}`, body);
export const bulkUpsertAudienceContacts = (audienceId: string, ws: string, contacts: { email: string; first_name?: string; last_name?: string }[]) =>
  post<{ created: number; updated: number; invalid: number }>(`/audiences/${audienceId}/contacts/bulk?workspace_id=${ws}`, { contacts });
export const updateAudienceContact = (audienceId: string, contactId: string, ws: string, body: { first_name?: string; last_name?: string; unsubscribed?: boolean }) =>
  apiRequest<AudienceContact>(`/audiences/${audienceId}/contacts/${contactId}?workspace_id=${ws}`, { method: 'PATCH', body: JSON.stringify(body) });
export const deleteAudienceContact = (audienceId: string, contactId: string, ws: string) =>
  apiRequest<void>(`/audiences/${audienceId}/contacts/${contactId}?workspace_id=${ws}`, { method: 'DELETE' });

export interface BroadcastItem {
  id: string; workspace_id: string; audience_id: string | null; smart_list_id: string | null; template_id: string | null;
  name: string; from: string; from_email: string; reply_to: string | null; subject: string; status: string;
  track_opens: boolean; track_clicks: boolean; tags: { name: string; value: string }[];
  total_recipients: number; queued_count: number; suppressed_count: number;
  scheduled_at: string | null; sent_at: string | null; created_at: string | null;
  html?: string | null; text?: string | null;
  stats?: { by_status: Record<string, number>; opens: number; clicks: number };
}
export const listBroadcasts = (ws: string) => apiRequest<BroadcastItem[]>(`/broadcasts?workspace_id=${ws}`);
export const getBroadcast = (id: string, ws: string) => apiRequest<BroadcastItem>(`/broadcasts/${id}?workspace_id=${ws}`);
export const createBroadcast = (body: {
  workspace_id: string; audience_id?: string; name: string; from: string; subject: string;
  html?: string; text?: string; reply_to?: string; track_opens?: boolean; track_clicks?: boolean;
  scheduled_at?: string; tags?: { name: string; value: string }[];
}) => post<BroadcastItem>('/broadcasts', body);
export const sendBroadcast = (id: string, ws: string) => post<{ id: string; status: string; queued: number; suppressed: number; total: number }>(`/broadcasts/${id}/send?workspace_id=${ws}`);
export const cancelBroadcast = (id: string, ws: string) => post<{ id: string; status: string; cancelled_emails: number }>(`/broadcasts/${id}/cancel?workspace_id=${ws}`);
export const deleteBroadcast = (id: string, ws: string) => apiRequest<void>(`/broadcasts/${id}?workspace_id=${ws}`, { method: 'DELETE' });

export interface PipelineRunRecord {
  id: string; status: string; trigger: string; duration_ms: number;
  result: Record<string, unknown> | null; error: string | null; started_at: string | null; completed_at: string | null;
}
export interface PipelineStatusItem {
  name: string; description: string; cadence_seconds: number; running: boolean; run_count: number;
  consecutive_failures: number; last_status: string; last_run_at: string | null; last_duration_ms: number | null;
  last_result: Record<string, unknown> | null; last_error: string | null; last_trigger: string | null;
  recent_runs: PipelineRunRecord[];
}
export interface PipelineSnapshot {
  broker_mode: 'celery' | 'inline';
  timestamp: string;
  pipelines: PipelineStatusItem[];
  queues: Record<string, number>;
}
export const getPipelineStatus = (ws?: string) => apiRequest<PipelineSnapshot>(`/pipelines/status${ws ? `?workspace_id=${ws}` : ''}`);
export const triggerPipeline = (pipeline: string, workspace_id?: string) =>
  post<{ pipeline: string; results: Array<{ pipeline: string; status: string; duration_ms?: number; result?: Record<string, unknown>; error?: string | null }> }>('/pipelines/run', { pipeline, workspace_id });

export const getAgentPolicy = (ws: string) => apiRequest<AgentPolicy>(`/agent/policy?workspace_id=${ws}`);
export const saveAgentPolicy = (ws: string, body: Partial<AgentPolicy>) =>
  apiRequest<AgentPolicy>(`/agent/policy?workspace_id=${ws}`, { method: 'PUT', body: JSON.stringify(body) });
export const listDrafts = (ws: string, status?: string) => apiRequest<ReplyDraft[]>(`/agent/drafts?workspace_id=${ws}${status ? `&status=${status}` : ''}`);
export const approveDraft = (id: string, edit?: { subject?: string; body?: string }) => post<ReplyDraft>(`/agent/drafts/${id}/approve`, edit ?? {});
export const rejectDraft = (id: string) => post<ReplyDraft>(`/agent/drafts/${id}/reject`);
