/**
 * Auth API Client — Sandesh AI
 * Typed functions for authentication endpoints.
 */

import { apiRequest } from './client';

// ── Types ──────────────────────────────────────────────────────

export interface User {
  id: string;
  name: string | null;
  email: string;
  email_verified?: boolean;
  is_verified?: boolean;
  avatar_url: string | null;
  organization_id?: string;
  workspace_id?: string;
  created_at?: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

// ── API Functions ──────────────────────────────────────────────

export async function register(payload: RegisterPayload): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/auth/register', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function login(payload: LoginPayload): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/auth/login', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export async function logout(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/auth/logout', { method: 'POST' });
}

export async function getMe(): Promise<User> {
  return apiRequest<User>('/auth/me');
}

export async function verifyEmail(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/auth/verify-email', { method: 'POST' });
}

export async function forgotPassword(email: string): Promise<{ message: string }> {
  return apiRequest<{ message: string }>(`/auth/forgot-password?email=${encodeURIComponent(email)}`, {
    method: 'POST',
  });
}

export async function resetPassword(): Promise<{ message: string }> {
  return apiRequest<{ message: string }>('/auth/reset-password', { method: 'POST' });
}
