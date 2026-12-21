'use client';

import { apiRequest } from './api/client';

export interface UserSession {
  user: {
    id: string;
    email: string;
    name?: string | null;
    organizationId?: string;
    workspaceId?: string;
  } | null;
}

// Storage keys
const SESSION_KEY = 'nexsas_session';
const TOKEN_KEY = 'nexsas_token';
const ONBOARDING_KEY = 'nexsas_onboarding_completed';

const DEFAULT_WORKSPACE_ID = '00000000-0000-0000-0000-000000000001';
const DEFAULT_ORG_ID = '00000000-0000-0000-0000-000000000001';

export function getLocalSession(): UserSession['user'] {
  if (typeof window === 'undefined') return null;
  const stored = localStorage.getItem(SESSION_KEY);
  if (!stored) return null;
  try {
    return JSON.parse(stored);
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string) {
  if (typeof window === 'undefined') return;
  localStorage.setItem(TOKEN_KEY, token);
  // Also store in cookie for middleware access if needed
  document.cookie = `nexsas_token=${encodeURIComponent(token)}; path=/; max-age=604800; SameSite=Lax`;
}

export function getActiveWorkspaceId(): string {
  const session = getLocalSession();
  return session?.workspaceId || DEFAULT_WORKSPACE_ID;
}

export function getActiveOrganizationId(): string {
  const session = getLocalSession();
  return session?.organizationId || DEFAULT_ORG_ID;
}

export function setLocalSession(user: NonNullable<UserSession['user']>) {
  if (typeof window === 'undefined') return;
  localStorage.setItem(SESSION_KEY, JSON.stringify(user));
}

export function clearLocalSession() {
  if (typeof window === 'undefined') return;
  localStorage.removeItem(SESSION_KEY);
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(ONBOARDING_KEY);
  document.cookie = 'nexsas_token=; path=/; max-age=0; SameSite=Lax';
}

export function isOnboardingCompleted(): boolean {
  if (typeof window === 'undefined') return false;
  return localStorage.getItem(ONBOARDING_KEY) === 'true';
}

export function markOnboardingCompleted() {
  if (typeof window === 'undefined') return;
  localStorage.setItem(ONBOARDING_KEY, 'true');
}

export async function resolveActiveOrganizationId(): Promise<string> {
  const session = getLocalSession();
  if (session?.organizationId) return session.organizationId;
  try {
    const orgs = await apiRequest<{ id: string }[]>('/organizations');
    if (orgs?.length > 0) {
      return orgs[0].id;
    }
  } catch {
    // ignore if unauthenticated
  }
  return '';
}

export async function resolveActiveWorkspaceId(): Promise<string> {
  if (typeof window !== 'undefined') {
    const stored = localStorage.getItem('nexsas_workspace_id');
    if (stored) return stored;
    const session = getLocalSession();
    if (session?.workspaceId) return session.workspaceId;
  }
  try {
    const orgs = await apiRequest<{ id: string }[]>('/organizations');
    if (orgs?.length > 0) {
      const wss = await apiRequest<{ id: string }[]>(`/workspaces?organization_id=${orgs[0].id}`);
      if (wss?.length > 0) {
        if (typeof window !== 'undefined') {
          localStorage.setItem('nexsas_workspace_id', wss[0].id);
        }
        return wss[0].id;
      }
    }
  } catch {
    // ignore if unauthenticated
  }
  return '';
}
