/**
 * Mailboxes API Client — Sandesh AI
 * Typed functions for OAuth, IMAP/SMTP mailbox management, sync, and testing.
 */

import { apiRequest } from './client';

export interface Mailbox {
  id: string;
  workspace_id: string;
  display_name: string;
  from_name: string;
  email: string;
  provider?: string;
  auth_type?: 'PASSWORD' | 'OAUTH2';
  smtp_host?: string;
  smtp_port?: number;
  imap_host?: string;
  imap_port?: number;
  username?: string;
  smtp_encryption?: string;
  imap_encryption?: string;
  status?: string;
  sync_status?: string;
  last_synced_at?: string | null;
  sync_error?: string | null;
  is_active: boolean;
  is_default: boolean;
  daily_limit: number;
  hourly_limit?: number;
  sent_today: number;
  created_at: string;
}

export interface MailboxCreatePayload {
  workspace_id: string;
  display_name: string;
  from_name: string;
  email: string;
  provider?: string;
  smtp_host?: string;
  smtp_port?: number;
  imap_host?: string;
  imap_port?: number;
  username?: string;
  password?: string;
  smtp_encryption?: string;
  imap_encryption?: string;
  daily_limit?: number;
  hourly_limit?: number;
  is_default?: boolean;
}

export interface OAuthConnectPayload {
  workspace_id: string;
  auth_code: string;
  display_name?: string;
  from_name?: string;
  redirect_uri?: string;
}

export interface MailboxUpdatePayload {
  display_name?: string;
  from_name?: string;
  smtp_host?: string;
  smtp_port?: number;
  imap_host?: string;
  imap_port?: number;
  username?: string;
  password?: string;
  smtp_encryption?: string;
  imap_encryption?: string;
  daily_limit?: number;
  hourly_limit?: number;
  is_active?: boolean;
}

export interface MailboxTestResult {
  success: boolean;
  message?: string;
  smtp_message?: string;
  imap_message?: string;
  status?: string;
}

export async function getMailboxes(workspaceId: string): Promise<Mailbox[]> {
  return apiRequest<Mailbox[]>(`/mailboxes?workspace_id=${workspaceId}`);
}

export async function createMailbox(payload: MailboxCreatePayload): Promise<Mailbox> {
  return apiRequest<Mailbox>('/mailboxes', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function connectGmailOAuth(payload: OAuthConnectPayload): Promise<Mailbox> {
  return apiRequest<Mailbox>('/mailboxes/connect/gmail', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function connectOutlookOAuth(payload: OAuthConnectPayload): Promise<Mailbox> {
  return apiRequest<Mailbox>('/mailboxes/connect/outlook', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function syncMailbox(mailboxId: string): Promise<{ status: string; synced_count?: number; error?: string }> {
  return apiRequest<{ status: string; synced_count?: number; error?: string }>(
    `/mailboxes/${mailboxId}/sync`,
    { method: 'POST' }
  );
}

export async function updateMailbox(id: string, payload: MailboxUpdatePayload): Promise<Mailbox> {
  return apiRequest<Mailbox>(`/mailboxes/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function deleteMailbox(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/mailboxes/${id}`, { method: 'DELETE' });
}

export async function testMailbox(id: string): Promise<MailboxTestResult> {
  return apiRequest<MailboxTestResult>(`/mailboxes/${id}/test`, { method: 'POST' });
}

export async function testMailboxCredentials(payload: {
  smtp_host: string;
  smtp_port: number;
  username: string;
  password: string;
  smtp_encryption?: string;
  imap_host?: string;
  imap_port?: number;
  imap_encryption?: string;
}): Promise<MailboxTestResult> {
  return apiRequest<MailboxTestResult>('/mailboxes/test-credentials', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function sendTestEmail(
  id: string,
  recipientEmail: string
): Promise<{ success: boolean; message: string; message_id?: string }> {
  return apiRequest<{ success: boolean; message: string; message_id?: string }>(
    `/mailboxes/${id}/send-test`,
    {
      method: 'POST',
      body: JSON.stringify({ recipient_email: recipientEmail }),
    }
  );
}
