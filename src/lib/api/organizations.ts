/**
 * Organizations API Client  Sandesh AI
 * Typed functions for organization management endpoints.
 */

import { apiRequest } from './client';

// -- Types ------------------------------------------------------

export interface Organization {
  id: string;
  name: string;
  slug: string;
  logo_url: string | null;
  created_at: string;
}

export interface Member {
  id: string;
  user_id: string;
  organization_id: string;
  role: string;
  user?: {
    id: string;
    name: string | null;
    email: string;
    email_verified: boolean;
    avatar_url: string | null;
    created_at: string;
  } | null;
  created_at: string;
}

export interface OrganizationCreatePayload {
  name: string;
  slug?: string;
  logo_url?: string;
}

// -- API Functions ----------------------------------------------

export async function getOrganizations(): Promise<Organization[]> {
  return apiRequest<Organization[]>('/organizations');
}

export async function getOrganization(id: string): Promise<Organization> {
  return apiRequest<Organization>(`/organizations/${id}`);
}

export async function createOrganization(payload: OrganizationCreatePayload): Promise<Organization> {
  return apiRequest<Organization>('/organizations', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function updateOrganization(
  id: string,
  payload: Partial<OrganizationCreatePayload>
): Promise<Organization> {
  return apiRequest<Organization>(`/organizations/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function getOrganizationMembers(orgId: string): Promise<Member[]> {
  return apiRequest<Member[]>(`/organizations/${orgId}/members`);
}

export async function inviteOrganizationMember(
  orgId: string,
  email: string,
  role: string
): Promise<Member> {
  return apiRequest<Member>(`/organizations/${orgId}/members`, {
    method: 'POST',
    body: JSON.stringify({ email, role }),
  });
}
