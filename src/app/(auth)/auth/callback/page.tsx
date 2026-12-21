'use client';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { FormEvent, Suspense, useEffect, useState } from 'react';
import { useArloAuth } from '@/src/context/ArloAuthContext';
import {
  ArloAuthError,
  arloExchangeOAuthCallback,
  arloVerifyMfaLogin,
} from '@/src/lib/arlo-auth';

function CallbackInner() {
  const router = useRouter();
  const params = useSearchParams();
  const { applyArloSession } = useArloAuth();

  const [status, setStatus] = useState<'exchanging' | 'mfa' | 'error'>('exchanging');
  const [challengeToken, setChallengeToken] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const code = params.get('code');
    const state = params.get('state');
    const oauthErr = params.get('error');

    if (oauthErr) {
      setError(`Sign-in cancelled or failed: ${oauthErr}`);
      setStatus('error');
      return;
    }
    if (!code || !state) {
      setError('Missing OAuth authorization code or state parameter.');
      setStatus('error');
      return;
    }

    let cancelled = false;
    arloExchangeOAuthCallback(code, state)
      .then(async (res) => {
        if (cancelled) return;
        if (res.mfa_required && res.challenge_token) {
          setChallengeToken(res.challenge_token);
          setStatus('mfa');
          return;
        }
        if (res.access_token) {
          await applyArloSession({
            access_token: res.access_token,
            refresh_token: res.refresh_token,
            expires_in: res.expires_in,
            user: res.user,
          });
          router.replace('/dashboard');
        } else {
          setError('OAuth exchange succeeded without an access token.');
          setStatus('error');
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof ArloAuthError ? err.message : 'OAuth sign-in failed.');
        setStatus('error');
      });

    return () => {
      cancelled = true;
    };
  }, [params, router, applyArloSession]);

  async function handleMfa(e: FormEvent) {
    e.preventDefault();
    try {
      const res = await arloVerifyMfaLogin(challengeToken, mfaCode.trim());
      await applyArloSession(res);
      router.replace('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Invalid verification code.');
    }
  }

  if (status === 'exchanging') {
    return (
      <div className="text-center space-y-3 py-8">
        <div className="mx-auto size-8 animate-spin rounded-full border-2 border-indigo-600 border-t-transparent" />
        <p className="text-sm text-gray-600">Completing secure Arlo Auth sign-in…</p>
      </div>
    );
  }

  if (status === 'mfa') {
    return (
      <form onSubmit={handleMfa} className="space-y-4">
        <h2 className="text-xl font-bold text-gray-900">Two-factor verification</h2>
        {error && <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}
        <input
          type="text"
          required
          value={mfaCode}
          onChange={(e) => setMfaCode(e.target.value)}
          placeholder="6-digit code"
          className="w-full h-12 px-4 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 font-mono text-center text-lg tracking-widest"
        />
        <button type="submit" className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer">
          Verify & Continue
        </button>
      </form>
    );
  }

  return (
    <div className="space-y-4 text-center py-6">
      <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">{error}</div>
      <Link href="/sign-in" className="inline-block px-5 py-2.5 rounded-xl bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700">
        Back to Sign In
      </Link>
    </div>
  );
}

export default function ArloOAuthCallbackPage() {
  return (
    <Suspense fallback={<div className="text-center text-sm text-gray-400">Loading callback…</div>}>
      <CallbackInner />
    </Suspense>
  );
}
