/**
 * Audit Logs API Client
 */

import { apiRequest } from './client';

export interface AuditLogItem {
  id: string;
  organization_id?: string;
  workspace_id?: string;
  user_id?: string;
  action: string;
  details: Record<string, any>;
  created_at: string;
}

export async function getAuditLogs(orgId: string, actionFilter?: string): Promise<AuditLogItem[]> {
  const query = actionFilter ? `&action=${encodeURIComponent(actionFilter)}` : '';
  return apiRequest<AuditLogItem[]>(`/audit-logs?organization_id=${orgId}${query}`);
}
