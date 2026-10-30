/**
 * Centralized API Client — Sandesh AI Multi-Tenant SaaS
 * Handles base API calls, authorization tokens, and uniform error responses.
 */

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
  const user = typeof window !== 'undefined' ? localStorage.getItem('nexsas_session') : null;
  const parsedUser = user ? JSON.parse(user) : null;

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
    try {
      const errJson = await response.json();
      errorDetail = errJson.detail || errorDetail;
    } catch {
      errorDetail = response.statusText;
    }

    if (response.status === 401) {
      if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/sign-in') && !window.location.pathname.startsWith('/login')) {
        localStorage.removeItem('nexsas_session');
        localStorage.removeItem('nexsas_token');
      }
    }

    throw new ApiError(response.status, errorDetail);
  }

  return response.json() as Promise<T>;
}
