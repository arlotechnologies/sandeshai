/**
 * Notifications API Client — Sandesh AI
 */

import { apiRequest } from './client';

export interface NotificationItem {
  id: string;
  workspace_id: string;
  type: string;
  title: string;
  message: string;
  link?: string;
  is_read: boolean;
  metadata?: Record<string, any>;
  created_at: string;
}

export async function getNotifications(
  workspaceId: string,
  unreadOnly: boolean = false,
  limit: number = 30
): Promise<NotificationItem[]> {
  return apiRequest<NotificationItem[]>(
    `/notifications?workspace_id=${workspaceId}&unread_only=${unreadOnly}&limit=${limit}`
  );
}

export async function getUnreadNotificationCount(workspaceId: string): Promise<{ unread_count: number }> {
  return apiRequest<{ unread_count: number }>(`/notifications/unread-count?workspace_id=${workspaceId}`);
}

export async function markNotificationRead(id: string, workspaceId: string): Promise<{ id: string; is_read: boolean }> {
  return apiRequest<{ id: string; is_read: boolean }>(
    `/notifications/${id}/read?workspace_id=${workspaceId}`,
    { method: 'PATCH' }
  );
}

export async function markAllNotificationsRead(workspaceId: string): Promise<{ success: boolean }> {
  return apiRequest<{ success: boolean }>(`/notifications/read-all?workspace_id=${workspaceId}`, {
    method: 'POST',
  });
}
