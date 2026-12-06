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

export const getAgentPolicy = (ws: string) => apiRequest<AgentPolicy>(`/agent/policy?workspace_id=${ws}`);
export const saveAgentPolicy = (ws: string, body: Partial<AgentPolicy>) =>
  apiRequest<AgentPolicy>(`/agent/policy?workspace_id=${ws}`, { method: 'PUT', body: JSON.stringify(body) });
export const listDrafts = (ws: string, status?: string) => apiRequest<ReplyDraft[]>(`/agent/drafts?workspace_id=${ws}${status ? `&status=${status}` : ''}`);
export const approveDraft = (id: string, edit?: { subject?: string; body?: string }) => post<ReplyDraft>(`/agent/drafts/${id}/approve`, edit ?? {});
export const rejectDraft = (id: string) => post<ReplyDraft>(`/agent/drafts/${id}/reject`);
