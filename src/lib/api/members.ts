/**
 * Team Members & Invitations Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface Member {
  id: string;
  organization_id: string;
  user_id: string;
  name: string;
  email: string;
  role: 'OWNER' | 'ADMIN' | 'MEMBER';
  created_at: string;
}

export interface Invitation {
  id: string;
  organization_id: string;
  email: string;
  role: string;
  invitation_link?: string;
  raw_token?: string;
  expires_at: string;
  created_at: string;
}

export async function getMembers(orgId: string): Promise<Member[]> {
  return apiRequest<Member[]>(`/members?organization_id=${orgId}`);
}

export async function updateMemberRole(userId: string, orgId: string, role: string): Promise<any> {
  return apiRequest<any>(`/members/${userId}?organization_id=${orgId}`, {
    method: 'PATCH',
    body: JSON.stringify({ role }),
  });
}

export async function removeMember(userId: string, orgId: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/members/${userId}?organization_id=${orgId}`, {
    method: 'DELETE',
  });
}

export async function getInvitations(orgId: string): Promise<Invitation[]> {
  return apiRequest<Invitation[]>(`/invitations?organization_id=${orgId}`);
}

export async function createInvitation(payload: {
  organization_id: string;
  email: string;
  role: string;
}): Promise<Invitation> {
  return apiRequest<Invitation>('/invitations', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function revokeInvitation(id: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/invitations/${id}`, {
    method: 'DELETE',
  });
}

export async function acceptInvitation(token: string): Promise<any> {
  return apiRequest<any>('/invitations/accept', {
    method: 'POST',
    body: JSON.stringify({ token }),
  });
}
