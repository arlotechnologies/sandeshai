import { cookies } from 'next/headers';
import { NextResponse } from 'next/server';
import {
  ARLO_ACCESS_COOKIE,
  ARLO_REFRESH_COOKIE,
  LOCAL_TOKEN_COOKIE,
  getArloServerConfig,
  getServerArloUser,
} from '@/src/lib/arlo-server';

const isProd = process.env.NODE_ENV === 'production';

function setSessionCookies(res: NextResponse, accessToken: string, refreshToken?: string, expiresIn = 900) {
  res.cookies.set(ARLO_ACCESS_COOKIE, accessToken, {
    httpOnly: true,
    secure: isProd,
    sameSite: 'lax',
    path: '/',
    maxAge: Math.max(60, expiresIn),
  });
  res.cookies.set(LOCAL_TOKEN_COOKIE, accessToken, {
    httpOnly: false,
    secure: isProd,
    sameSite: 'lax',
    path: '/',
    maxAge: Math.max(60, expiresIn),
  });
  if (refreshToken) {
    res.cookies.set(ARLO_REFRESH_COOKIE, refreshToken, {
      httpOnly: true,
      secure: isProd,
      sameSite: 'lax',
      path: '/',
      maxAge: 60 * 60 * 24 * 30, // 30 days
    });
  }
}

export async function POST(request: Request) {
  try {
    const body = await request.json();
    const accessToken = typeof body?.access_token === 'string' ? body.access_token.trim() : '';
    const refreshToken = typeof body?.refresh_token === 'string' ? body.refresh_token.trim() : undefined;
    const expiresIn = typeof body?.expires_in === 'number' ? body.expires_in : 900;
    if (!accessToken) {
      return NextResponse.json({ error: 'access_token is required' }, { status: 400 });
    }
    const res = NextResponse.json({ ok: true });
    setSessionCookies(res, accessToken, refreshToken, expiresIn);
    return res;
  } catch {
    return NextResponse.json({ error: 'Invalid session payload' }, { status: 400 });
  }
}

export async function GET(request: Request) {
  const user = await getServerArloUser(request);
  if (user) {
    return NextResponse.json({
      authenticated: true,
      provider: user.provider,
      access_token: user.accessToken || undefined,
      user: {
        id: user.id,
        email: user.email,
        name: user.name,
        emailVerified: user.emailVerified,
      },
    });
  }

  // Attempt one silent refresh using the HttpOnly refresh token cookie
  const cookieStore = await cookies();
  const refreshToken = cookieStore.get(ARLO_REFRESH_COOKIE)?.value;
  const { apiUrl, clientId, enabled } = getArloServerConfig();
  if (refreshToken && enabled) {
    try {
      const refreshRes = await fetch(`${apiUrl}/api/v1/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ client_id: clientId, refresh_token: refreshToken }),
        cache: 'no-store',
      });
      if (refreshRes.ok) {
        const next = await refreshRes.json();
        const meRes = await fetch(`${apiUrl}/api/v1/auth/me`, {
          headers: { Authorization: `Bearer ${next.access_token}` },
          cache: 'no-store',
        });
        const me = meRes.ok ? await meRes.json() : next.user || {};
        const email = String(me.email || '');
        const res = NextResponse.json({
          authenticated: true,
          provider: 'arlo',
          access_token: next.access_token,
          user: {
            id: String(me.id || me.sub || ''),
            email,
            name: String(me.name || me.display_name || email.split('@')[0] || 'User'),
            emailVerified: Boolean(me.email_verified),
          },
        });
        setSessionCookies(res, next.access_token, next.refresh_token || refreshToken, next.expires_in || 900);
        return res;
      }
    } catch {
      // fall through to unauthenticated response
    }
  }

  const unauth = NextResponse.json({ authenticated: false }, { status: 401 });
  unauth.cookies.set(ARLO_ACCESS_COOKIE, '', { path: '/', maxAge: 0 });
  unauth.cookies.set(ARLO_REFRESH_COOKIE, '', { path: '/', maxAge: 0 });
  unauth.cookies.set(LOCAL_TOKEN_COOKIE, '', { path: '/', maxAge: 0 });
  return unauth;
}

export async function DELETE() {
  const cookieStore = await cookies();
  const accessToken = cookieStore.get(ARLO_ACCESS_COOKIE)?.value;
  const refreshToken = cookieStore.get(ARLO_REFRESH_COOKIE)?.value;
  const { apiUrl, clientId, enabled } = getArloServerConfig();

  if (enabled && (accessToken || refreshToken)) {
    try {
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (accessToken) headers['Authorization'] = `Bearer ${accessToken}`;
      await fetch(`${apiUrl}/api/v1/auth/logout`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ client_id: clientId, refresh_token: refreshToken || undefined }),
      });
    } catch {
      // Still clear local cookies even if remote logout fails
    }
  }

  const res = NextResponse.json({ ok: true });
  res.cookies.set(ARLO_ACCESS_COOKIE, '', { path: '/', maxAge: 0 });
  res.cookies.set(ARLO_REFRESH_COOKIE, '', { path: '/', maxAge: 0 });
  res.cookies.set(LOCAL_TOKEN_COOKIE, '', { path: '/', maxAge: 0 });
  return res;
}
