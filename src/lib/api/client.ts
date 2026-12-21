/**
 * Centralized API Client — Sandesh AI Multi-Tenant SaaS
 * Handles base API calls, authorization tokens, and uniform error responses.
 */

import { DEMO_MODE } from '../demo';

const getApiBase = (): string => {
  if (process.env.NEXT_PUBLIC_API_URL) {
    return process.env.NEXT_PUBLIC_API_URL;
  }
  if (typeof window !== 'undefined') {
    return '/api/v1';
  }
  return 'http://localhost:8000/api/v1';
};

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(status: number, message: string, data?: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

export async function apiRequest<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('nexsas_token') : null;
  let parsedUser: { email?: string } | null = null;
  if (typeof window !== 'undefined') {
    const user = localStorage.getItem('nexsas_session');
    if (user) {
      try {
        parsedUser = JSON.parse(user);
      } catch {
        parsedUser = null;
      }
    }
  }

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (parsedUser?.email) {
    headers['X-User-Email'] = parsedUser.email;
  }

  const apiBase = getApiBase();
  const response = await fetch(`${apiBase}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorDetail = 'An error occurred';
    let errorData: unknown = undefined;
    try {
      const errJson = await response.json();
      errorData = errJson;
      if (typeof errJson.detail === 'string') {
        errorDetail = errJson.detail;
      } else if (Array.isArray(errJson.detail)) {
        errorDetail = errJson.detail
          .map((d: { loc?: unknown[]; msg?: string }) => (d?.msg ? d.msg : JSON.stringify(d)))
          .join('; ');
      } else if (errJson.detail) {
        errorDetail = JSON.stringify(errJson.detail);
      }
    } catch {
      errorDetail = response.statusText;
    }

    if (response.status === 401 && !DEMO_MODE) {
      if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/sign-in') && !window.location.pathname.startsWith('/login')) {
        localStorage.removeItem('nexsas_session');
        localStorage.removeItem('nexsas_token');
      }
    }

    throw new ApiError(response.status, errorDetail, errorData);
  }

  if (response.status === 204 || response.headers.get('content-length') === '0') {
    return undefined as T;
  }

  const text = await response.text();
  if (!text) {
    return undefined as T;
  }
  return JSON.parse(text) as T;
}
