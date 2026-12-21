'use client';

import {
  createContext,
  ReactNode,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import {
  ArloSessionResponse,
  clearArloSessionCookie,
  persistArloSessionCookie,
} from '@/src/lib/arlo-auth';
import {
  clearLocalSession,
  getLocalSession,
  getToken,
  setLocalSession,
  setToken,
} from '@/src/lib/auth-helpers';
import { DEMO_EMAIL, DEMO_MODE, bootstrapDemoSession } from '@/src/lib/demo';

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  emailVerified?: boolean;
  avatarUrl?: string | null;
  organizationId?: string | null;
  workspaceId?: string | null;
  provider?: 'arlo' | 'local' | 'demo';
}

interface ArloAuthContextValue {
  isLoaded: boolean;
  isSignedIn: boolean;
  user: AuthUser | null;
  accessToken: string | null;
  applyArloSession: (session: ArloSessionResponse) => Promise<AuthUser | null>;
  refresh: () => Promise<void>;
  signOut: (redirectTo?: string) => Promise<void>;
}

const ArloAuthContext = createContext<ArloAuthContextValue | null>(null);

async function syncWithBackend(accessToken: string, fallback?: Partial<AuthUser>): Promise<AuthUser | null> {
  const backendBase = process.env.NEXT_PUBLIC_API_URL || '/api/v1';
  try {
    const res = await fetch(`${backendBase}/auth/arlo/sync`, {
      method: 'POST',
      headers: {
        Authorization: `Bearer ${accessToken}`,
        'Content-Type': 'application/json',
      },
    });
    if (res.ok) {
      const data = await res.json();
      const synced: AuthUser = {
        id: data.user?.id || fallback?.id || '',
        email: data.user?.email || fallback?.email || '',
        name: data.user?.name || fallback?.name || data.user?.email?.split('@')[0] || 'User',
        emailVerified: Boolean(data.user?.is_verified ?? fallback?.emailVerified ?? true),
        avatarUrl: data.user?.avatar_url || null,
        organizationId: data.organization_id || null,
        workspaceId: data.workspace_id || null,
        provider: data.user?.auth_provider === 'arlo' ? 'arlo' : 'local',
      };
      setToken(accessToken);
      setLocalSession({
        id: synced.id,
        email: synced.email,
        name: synced.name,
        organizationId: synced.organizationId || undefined,
        workspaceId: synced.workspaceId || undefined,
      });
      if (synced.workspaceId && typeof window !== 'undefined') {
        localStorage.setItem('nexsas_workspace_id', synced.workspaceId);
        localStorage.setItem('nexsas_onboarding_completed', 'true');
      }
      return synced;
    }
  } catch {
    // Fallback to client identity if backend temporarily unavailable
  }
  if (fallback?.email) {
    setToken(accessToken);
    setLocalSession({
      id: fallback.id || '',
      email: fallback.email,
      name: fallback.name || fallback.email.split('@')[0],
    });
    return {
      id: fallback.id || '',
      email: fallback.email,
      name: fallback.name || fallback.email.split('@')[0],
      emailVerified: fallback.emailVerified,
      provider: 'arlo',
    };
  }
  return null;
}

export function ArloAuthProvider({ children }: { children: ReactNode }) {
  const [isLoaded, setIsLoaded] = useState(false);
  const [user, setUser] = useState<AuthUser | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);

  const loadSession = useCallback(async () => {
    if (DEMO_MODE) {
      await bootstrapDemoSession();
      const local = getLocalSession();
      setUser({
        id: local?.id || 'demo-user',
        email: local?.email || DEMO_EMAIL,
        name: local?.name || 'Demo User',
        emailVerified: true,
        organizationId: local?.organizationId || null,
        workspaceId: local?.workspaceId || null,
        provider: 'demo',
      });
      setAccessToken(null);
      setIsLoaded(true);
      return;
    }

    try {
      const res = await fetch('/api/auth/arlo/session', { cache: 'no-store' });
      if (res.ok) {
        const data = await res.json();
        if (data?.authenticated && data?.user) {
          const tok = data.access_token || getToken() || '';
          const synced = tok
            ? await syncWithBackend(tok, {
                id: data.user.id,
                email: data.user.email,
                name: data.user.name,
                emailVerified: data.user.emailVerified,
              })
            : null;
          setAccessToken(tok || null);
          setUser(
            synced || {
              id: data.user.id,
              email: data.user.email,
              name: data.user.name,
              emailVerified: data.user.emailVerified,
              provider: data.provider || 'arlo',
            }
          );
          setIsLoaded(true);
          return;
        }
      }
    } catch {
      // fall through to local session check
    }

    const storedToken = getToken();
    const local = getLocalSession();
    if (storedToken && local?.email) {
      setAccessToken(storedToken);
      setUser({
        id: local.id,
        email: local.email,
        name: local.name || local.email.split('@')[0],
        organizationId: local.organizationId || null,
        workspaceId: local.workspaceId || null,
        provider: 'local',
      });
    } else {
      setUser(null);
      setAccessToken(null);
    }
    setIsLoaded(true);
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  // Periodically refresh short-lived Arlo access tokens (15m TTL) every 10 minutes
  useEffect(() => {
    if (DEMO_MODE || !user || user.provider !== 'arlo') return;
    const timer = setInterval(() => {
      loadSession();
    }, 10 * 60 * 1000);
    return () => clearInterval(timer);
  }, [user, loadSession]);

  const applyArloSession = useCallback(async (session: ArloSessionResponse): Promise<AuthUser | null> => {
    await persistArloSessionCookie(session);
    const synced = await syncWithBackend(session.access_token, {
      id: session.user?.id,
      email: session.user?.email,
      name: session.user?.name || session.user?.display_name || undefined,
      emailVerified: session.user?.email_verified,
      provider: 'arlo',
    });
    setAccessToken(session.access_token);
    setUser(synced);
    setIsLoaded(true);
    return synced;
  }, []);

  const signOut = useCallback(async (redirectTo = '/') => {
    await clearArloSessionCookie();
    clearLocalSession();
    setUser(null);
    setAccessToken(null);
    if (typeof window !== 'undefined') {
      window.location.assign(redirectTo);
    }
  }, []);

  const value = useMemo<ArloAuthContextValue>(
    () => ({
      isLoaded,
      isSignedIn: Boolean(user),
      user,
      accessToken,
      applyArloSession,
      refresh: loadSession,
      signOut,
    }),
    [isLoaded, user, accessToken, applyArloSession, loadSession, signOut]
  );

  return <ArloAuthContext.Provider value={value}>{children}</ArloAuthContext.Provider>;
}

export function useArloAuth(): ArloAuthContextValue {
  const ctx = useContext(ArloAuthContext);
  if (!ctx) {
    throw new Error('useArloAuth must be used inside <ArloAuthProvider>.');
  }
  return ctx;
}
