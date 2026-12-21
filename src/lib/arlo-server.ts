/**
 * Server-side Arlo Auth session verification helper for Next.js Route Handlers.
 * Reads HttpOnly cookies set by `/api/auth/arlo/session` or Authorization Bearer header,
 * verifies against Arlo Auth `/api/v1/auth/me` (or falls back to local backend `/api/v1/auth/me`).
 */

import { cookies } from 'next/headers';
import { DEMO_EMAIL, DEMO_MODE } from './demo';

export const ARLO_ACCESS_COOKIE = 'arlo_access_token';
export const ARLO_REFRESH_COOKIE = 'arlo_refresh_token';
export const LOCAL_TOKEN_COOKIE = 'nexsas_token';

export interface ServerVerifiedUser {
  id: string;
  email: string;
  name: string;
  emailVerified: boolean;
  accessToken: string;
  provider: 'arlo' | 'local' | 'demo';
}

export function getArloServerConfig() {
  const apiUrl = (process.env.ARLO_API_URL || process.env.NEXT_PUBLIC_ARLO_API_URL || '').replace(/\/$/, '');
  const clientId = (process.env.ARLO_CLIENT_ID || process.env.NEXT_PUBLIC_ARLO_CLIENT_ID || '').trim();
  return { apiUrl, clientId, enabled: Boolean(apiUrl && clientId) };
}

export async function getServerArloUser(request?: Request): Promise<ServerVerifiedUser | null> {
  if (DEMO_MODE) {
    return {
      id: 'demo-user',
      email: DEMO_EMAIL,
      name: 'Demo User',
      emailVerified: true,
      accessToken: '',
      provider: 'demo',
    };
  }

  const cookieStore = await cookies();
  const headerAuth = request?.headers.get('authorization');
  const bearerFromHeader = headerAuth?.startsWith('Bearer ') ? headerAuth.slice(7).trim() : '';
  const accessToken =
    bearerFromHeader ||
    cookieStore.get(ARLO_ACCESS_COOKIE)?.value ||
    cookieStore.get(LOCAL_TOKEN_COOKIE)?.value ||
    '';

  if (!accessToken) {
    return null;
  }

  const { apiUrl, enabled } = getArloServerConfig();
  if (enabled) {
    try {
      const res = await fetch(`${apiUrl}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${accessToken}` },
        cache: 'no-store',
      });
      if (res.ok) {
        const data = await res.json();
        const email = String(data.email || '');
        const name = String(data.name || data.display_name || email.split('@')[0] || 'User');
        return {
          id: String(data.id || data.sub || ''),
          email,
          name,
          emailVerified: Boolean(data.email_verified),
          accessToken,
          provider: 'arlo',
        };
      }
    } catch {
      // fall through to backend check
    }
  }

  // Fallback: verify against FastAPI backend (handles local JWT or Arlo JWKS verification server-side)
  const backendBase = (process.env.BACKEND_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
  try {
    const res = await fetch(`${backendBase}/api/v1/auth/me`, {
      headers: { Authorization: `Bearer ${accessToken}` },
      cache: 'no-store',
    });
    if (res.ok) {
      const data = await res.json();
      const email = String(data.email || '');
      return {
        id: String(data.id || ''),
        email,
        name: String(data.name || email.split('@')[0] || 'User'),
        emailVerified: Boolean(data.is_verified ?? true),
        accessToken,
        provider: data.auth_provider === 'arlo' ? 'arlo' : 'local',
      };
    }
  } catch {
    // unreachable backend
  }

  return null;
}
