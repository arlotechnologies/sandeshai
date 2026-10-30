/**
 * Unified Inbox API Client — Sandesh AI
 * Client for synced email messages, AI intelligence, and priority inbox.
 */

import { apiRequest } from './client';

export interface EmailAnalysisData {
  intent: string;
  sentiment: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL';
  priority: string;
  urgency_score: number;
  buying_signals: string[];
  meeting_requested: boolean;
  followup_needed: boolean;
  objections: string[];
  questions: string[];
  unsubscribe_requested: boolean;
  positive_reply: boolean;
  negative_reply: boolean;
  short_summary?: string;
  key_points: string[];
  requested_action?: string;
  recommended_response?: string;
  confidence_score: number;
  model_used?: string;
  analyzed_at?: string;
}

export interface SyncedMessage {
  id: string;
  workspace_id: string;
  mailbox_id: string;
  provider_message_id: string;
  thread_id?: string;
  from_email: string;
  from_name?: string;
  to_emails: string[];
  cc_emails: string[];
  bcc_emails: string[];
  reply_to?: string;
  subject: string;
  body_text: string;
  body_html?: string;
  snippet?: string;
  folder: string;
  labels: string[];
  is_read: boolean;
  is_starred: boolean;
  is_archived: boolean;
  is_spam: boolean;
  is_sent: boolean;
  has_attachments: boolean;
  attachments: Array<{ filename: string; content_type: string; size: number }>;
  message_date: string;
  created_at: string;
  analysis?: EmailAnalysisData | null;
}

export interface InboxStats {
  total_messages: number;
  unread_count: number;
  priority_count: number;
  meetings_requested: number;
  positive_replies: number;
}

export async function getInboxStats(workspaceId: string): Promise<InboxStats> {
  return apiRequest<InboxStats>(`/inbox/stats?workspace_id=${workspaceId}`);
}

export async function getPriorityMessages(
  workspaceId: string,
  page: number = 1,
  pageSize: number = 25
): Promise<SyncedMessage[]> {
  return apiRequest<SyncedMessage[]>(
    `/inbox/priority?workspace_id=${workspaceId}&page=${page}&page_size=${pageSize}`
  );
}

export async function getInboxMessages(
  workspaceId: string,
  filterType?: string,
  folder?: string,
  search?: string,
  page: number = 1,
  pageSize: number = 25
): Promise<SyncedMessage[]> {
  const params = new URLSearchParams({
    workspace_id: workspaceId,
    page: page.toString(),
    page_size: pageSize.toString(),
  });
  if (filterType && filterType !== 'all') params.append('filter_type', filterType);
  if (folder) params.append('folder', folder);
  if (search) params.append('search', search);

  return apiRequest<SyncedMessage[]>(`/inbox/messages?${params.toString()}`);
}

export async function getMessageDetail(id: string, workspaceId: string): Promise<SyncedMessage> {
  return apiRequest<SyncedMessage>(`/inbox/messages/${id}?workspace_id=${workspaceId}`);
}

export async function toggleMessageRead(
  id: string,
  isRead: boolean,
  workspaceId: string
): Promise<{ id: string; is_read: boolean }> {
  return apiRequest<{ id: string; is_read: boolean }>(
    `/inbox/messages/${id}/read?is_read=${isRead}&workspace_id=${workspaceId}`,
    { method: 'PATCH' }
  );
}

export async function toggleMessageStar(
  id: string,
  isStarred: boolean,
  workspaceId: string
): Promise<{ id: string; is_starred: boolean }> {
  return apiRequest<{ id: string; is_starred: boolean }>(
    `/inbox/messages/${id}/star?is_starred=${isStarred}&workspace_id=${workspaceId}`,
    { method: 'PATCH' }
  );
}

export async function toggleMessageArchive(
  id: string,
  isArchived: boolean,
  workspaceId: string
): Promise<{ id: string; is_archived: boolean }> {
  return apiRequest<{ id: string; is_archived: boolean }>(
    `/inbox/messages/${id}/archive?is_archived=${isArchived}&workspace_id=${workspaceId}`,
    { method: 'PATCH' }
  );
}

export async function sendInboxReply(
  id: string,
  workspaceId: string,
  bodyText: string,
  subject?: string,
  toEmail?: string
): Promise<{ success: boolean; message_id?: string; sent_to: string }> {
  return apiRequest<{ success: boolean; message_id?: string; sent_to: string }>(
    `/inbox/messages/${id}/reply?workspace_id=${workspaceId}`,
    {
      method: 'POST',
      body: JSON.stringify({ body_text: bodyText, subject, to_email: toEmail }),
    }
  );
}
