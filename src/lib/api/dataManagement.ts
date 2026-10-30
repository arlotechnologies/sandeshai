/**
 * Data Export & Account Deletion API Client
 */

import { apiRequest } from './client';

export async function requestWorkspaceExport(workspaceId: string): Promise<{
  job_id: string;
  status: string;
  download_url: string;
  expires_at: string;
}> {
  return apiRequest<{
    job_id: string;
    status: string;
    download_url: string;
    expires_at: string;
  }>('/data/export', {
    method: 'POST',
    body: JSON.stringify({ workspace_id: workspaceId }),
  });
}

export async function deleteUserAccount(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/data/account-delete', {
    method: 'POST',
  });
}

export async function requestOrganizationDeletion(orgId: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/data/organization-delete?organization_id=${orgId}`, {
    method: 'POST',
  });
}
