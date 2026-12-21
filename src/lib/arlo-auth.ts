/**
 * Arlo Auth REST Client — built strictly from https://auth.arlotechnologies.in/docs
 *
 * Per the Arlo Auth docs, `@arlo-auth/js` is in preview and not yet published to npm,
 * so applications call `/api/v1/auth/*` directly with the environment's public `client_id`
 * (`arlo_pub_...`). Errors carry `status` and `receiptId` (`X-Arlo-Receipt`).
 */

export const ARLO_API_URL = (process.env.NEXT_PUBLIC_ARLO_API_URL || 'https://auth.arlotechnologies.in').replace(/\/$/, '');
export const ARLO_CLIENT_ID = (process.env.NEXT_PUBLIC_ARLO_CLIENT_ID || '').trim();
export const ARLO_ENABLED = Boolean(ARLO_API_URL && ARLO_CLIENT_ID);

export interface ArloUser {
  id: string;
  email: string;
  email_verified: boolean;
  name?: string | null;
  display_name?: string | null;
  avatar_url?: string | null;
  session_id?: string | null;
}

export interface ArloSessionResponse {
  access_token: string;
  refresh_token?: string;
  token_type?: string;
  expires_in?: number;
  user?: ArloUser;
}

export interface ArloLoginResult extends Partial<ArloSessionResponse> {
  mfa_required?: boolean;
  mfa_enrollment_required?: boolean;
  challenge_token?: string;
  expires_in?: number;
}

export interface ArloMfaStatus {
  enabled: boolean;
  recovery_codes_remaining?: number;
}

export interface ArloMfaEnrollment {
  secret: string;
  otpauth_uri: string;
}

export interface ArloDeviceSession {
  id: string;
  name?: string | null;
  user_agent?: string | null;
  ip_address?: string | null;
  last_active_at?: string | null;
  created_at?: string | null;
  is_current?: boolean;
}

export class ArloAuthError extends Error {
  status: number;
  receiptId: string | null;

  constructor(message: string, status: number, receiptId: string | null = null) {
    super(message);
    this.name = 'ArloAuthError';
    this.status = status;
    this.receiptId = receiptId;
  }
}

function authBase(): string {
  return `${ARLO_API_URL}/api/v1/auth`;
}

async function arloFetch<T>(
  path: string,
  options: RequestInit = {},
  accessToken?: string | null
): Promise<T> {
  if (!ARLO_CLIENT_ID && !accessToken) {
    throw new ArloAuthError(
      'Arlo Auth client ID is missing. Set NEXT_PUBLIC_ARLO_CLIENT_ID in your environment.',
      503
    );
  }
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string>),
  };
  if (accessToken) {
    headers['Authorization'] = `Bearer ${accessToken}`;
  }
  const res = await fetch(`${authBase()}${path}`, { ...options, headers });
  const receiptId = res.headers.get('X-Arlo-Receipt');
  if (!res.ok) {
    let msg = `Authentication request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === 'string') {
        msg = data.detail;
      } else if (Array.isArray(data?.detail)) {
        msg = data.detail.map((d: { msg?: string }) => d?.msg || JSON.stringify(d)).join('; ');
      }
    } catch {
      // ignore non-JSON body
    }
    throw new ArloAuthError(msg, res.status, receiptId);
  }
  if (res.status === 204 || res.headers.get('content-length') === '0') {
    return undefined as T;
  }
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}

// ------------------------------------------------------------------ Email & Password
export function arloSignUp(email: string, password: string) {
  return arloFetch<{ message?: string }>('/signup', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, email, password }),
  });
}

export function arloVerifyEmail(email: string, code: string) {
  return arloFetch<ArloLoginResult>('/verify-email', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, email, code }),
  });
}

export function arloResendVerification(email: string) {
  return arloFetch<{ message?: string }>('/resend-verification', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, email }),
  });
}

export function arloSignIn(email: string, password: string) {
  return arloFetch<ArloLoginResult>('/login', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, email, password }),
  });
}

export function arloRequestPasswordReset(email: string) {
  return arloFetch<{ message?: string }>('/password-reset/request', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, email }),
  });
}

export function arloConfirmPasswordReset(email: string, code: string, newPassword: string) {
  return arloFetch<{ message?: string }>('/password-reset/confirm', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, email, code, new_password: newPassword }),
  });
}

// ------------------------------------------------------------------ Sessions
export function arloGetMe(accessToken: string) {
  return arloFetch<ArloUser>('/me', { method: 'GET' }, accessToken);
}

export function arloRefreshSession(refreshToken: string) {
  return arloFetch<ArloSessionResponse>('/refresh', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, refresh_token: refreshToken }),
  });
}

export function arloLogout(accessToken?: string | null, refreshToken?: string | null) {
  return arloFetch<void>(
    '/logout',
    {
      method: 'POST',
      body: JSON.stringify({ client_id: ARLO_CLIENT_ID, refresh_token: refreshToken || undefined }),
    },
    accessToken
  );
}

// ------------------------------------------------------------------ Two-Factor (TOTP)
export function arloVerifyMfaLogin(challengeToken: string, code: string) {
  return arloFetch<ArloSessionResponse>('/mfa/verify-login', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, challenge_token: challengeToken, code }),
  });
}

export function arloBeginRequiredMfaEnrollment(challengeToken: string) {
  return arloFetch<ArloMfaEnrollment>('/mfa/required-enrollment', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, challenge_token: challengeToken }),
  });
}

export function arloCompleteRequiredMfaEnrollment(challengeToken: string, code: string) {
  return arloFetch<ArloSessionResponse & { recovery_codes?: string[] }>('/mfa/complete-required-enrollment', {
    method: 'POST',
    body: JSON.stringify({ client_id: ARLO_CLIENT_ID, challenge_token: challengeToken, code }),
  });
}

export function arloGetMfaStatus(accessToken: string) {
  return arloFetch<ArloMfaStatus>('/mfa/status', { method: 'GET' }, accessToken);
}

export function arloEnrollMfa(accessToken: string, password?: string) {
  return arloFetch<ArloMfaEnrollment>(
    '/mfa/enroll',
    { method: 'POST', body: JSON.stringify(password ? { password } : {}) },
    accessToken
  );
}

export function arloEnableMfa(accessToken: string, code: string) {
  return arloFetch<{ recovery_codes: string[] }>(
    '/mfa/enable',
    { method: 'POST', body: JSON.stringify({ code }) },
    accessToken
  );
}

export function arloRegenerateMfaRecoveryCodes(accessToken: string, code: string) {
  return arloFetch<{ recovery_codes: string[] }>(
    '/mfa/recovery-codes',
    { method: 'POST', body: JSON.stringify({ code }) },
    accessToken
  );
}

export function arloDisableMfa(accessToken: string, code: string) {
  return arloFetch<void>(
    '/mfa/disable',
    { method: 'POST', body: JSON.stringify({ code }) },
    accessToken
  );
}

// ------------------------------------------------------------------ Devices / Multi-session
export function arloListSessions(accessToken: string) {
  return arloFetch<{ sessions?: ArloDeviceSession[]; items?: ArloDeviceSession[] } | ArloDeviceSession[]>(
    '/sessions',
    { method: 'GET' },
    accessToken
  );
}

export function arloRenameSession(accessToken: string, sessionId: string, name: string) {
  return arloFetch<void>(`/sessions/${sessionId}/rename`, { method: 'POST', body: JSON.stringify({ name }) }, accessToken);
}

export function arloRevokeSession(accessToken: string, sessionId: string) {
  return arloFetch<void>(`/sessions/${sessionId}/revoke`, { method: 'POST' }, accessToken);
}

export function arloRevokeOtherSessions(accessToken: string) {
  return arloFetch<void>('/sessions/revoke-others', { method: 'POST' }, accessToken);
}

// ------------------------------------------------------------------ OAuth PKCE (Google & GitHub)
const PKCE_VERIFIER_KEY = 'arlo_pkce_verifier';
const PKCE_STATE_KEY = 'arlo_pkce_state';
const PKCE_REDIRECT_KEY = 'arlo_pkce_redirect';

function base64UrlEncode(bytes: Uint8Array): string {
  let str = '';
  for (let i = 0; i < bytes.length; i++) str += String.fromCharCode(bytes[i]);
  return btoa(str).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function randomToken(length = 32): string {
  const arr = new Uint8Array(length);
  crypto.getRandomValues(arr);
  return base64UrlEncode(arr);
}

export async function arloStartOAuth(provider: 'google' | 'github', redirectUri?: string): Promise<void> {
  if (!ARLO_CLIENT_ID) {
    throw new ArloAuthError('Arlo Auth client ID is not configured (NEXT_PUBLIC_ARLO_CLIENT_ID).', 503);
  }
  const uri = redirectUri || `${window.location.origin}/auth/callback`;
  const verifier = randomToken(48);
  const state = randomToken(24);
  const digest = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(verifier));
  const challenge = base64UrlEncode(new Uint8Array(digest));

  sessionStorage.setItem(PKCE_VERIFIER_KEY, verifier);
  sessionStorage.setItem(PKCE_STATE_KEY, state);
  sessionStorage.setItem(PKCE_REDIRECT_KEY, uri);

  const params = new URLSearchParams({
    client_id: ARLO_CLIENT_ID,
    redirect_uri: uri,
    code_challenge: challenge,
    code_challenge_method: 'S256',
    state,
  });
  window.location.assign(`${authBase()}/oauth/${provider}/authorize?${params.toString()}`);
}

export async function arloExchangeOAuthCallback(code: string, returnedState: string): Promise<ArloLoginResult> {
  const expectedState = sessionStorage.getItem(PKCE_STATE_KEY);
  const verifier = sessionStorage.getItem(PKCE_VERIFIER_KEY);
  const redirectUri = sessionStorage.getItem(PKCE_REDIRECT_KEY) || `${window.location.origin}/auth/callback`;

  sessionStorage.removeItem(PKCE_STATE_KEY);
  sessionStorage.removeItem(PKCE_VERIFIER_KEY);
  sessionStorage.removeItem(PKCE_REDIRECT_KEY);

  if (!expectedState || expectedState !== returnedState) {
    throw new ArloAuthError('OAuth state mismatch. Please start sign-in again.', 400);
  }
  if (!verifier) {
    throw new ArloAuthError('Missing PKCE verifier. Please start sign-in again.', 400);
  }

  return arloFetch<ArloLoginResult>('/oauth/token', {
    method: 'POST',
    body: JSON.stringify({
      grant_type: 'authorization_code',
      client_id: ARLO_CLIENT_ID,
      code,
      code_verifier: verifier,
      redirect_uri: redirectUri,
    }),
  });
}

// ------------------------------------------------------------------ Next.js HttpOnly cookie bridge
export async function persistArloSessionCookie(session: ArloSessionResponse): Promise<void> {
  await fetch('/api/auth/arlo/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(session),
  });
}

export async function clearArloSessionCookie(): Promise<void> {
  await fetch('/api/auth/arlo/session', { method: 'DELETE' }).catch(() => undefined);
}
