'use client';

import Link from 'next/link';
import { useRouter, useSearchParams } from 'next/navigation';
import { FormEvent, Suspense, useState } from 'react';
import { useArloAuth } from '@/src/context/ArloAuthContext';
import {
  ARLO_ENABLED,
  ArloAuthError,
  ArloMfaEnrollment,
  arloBeginRequiredMfaEnrollment,
  arloCompleteRequiredMfaEnrollment,
  arloSignIn,
  arloStartOAuth,
  arloVerifyMfaLogin,
} from '@/src/lib/arlo-auth';
import { DEMO_MODE } from '@/src/lib/demo';

type Step = 'credentials' | 'mfa_verify' | 'mfa_enroll_required';

function SignInForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const redirectTo = searchParams.get('redirect') || '/dashboard';
  const { applyArloSession } = useArloAuth();

  const [step, setStep] = useState<Step>('credentials');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [challengeToken, setChallengeToken] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [enrollData, setEnrollData] = useState<ArloMfaEnrollment | null>(null);
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [receiptId, setReceiptId] = useState<string | null>(null);

  function showError(err: unknown) {
    if (err instanceof ArloAuthError) {
      setError(err.message);
      setReceiptId(err.receiptId);
    } else {
      setError(err instanceof Error ? err.message : 'Sign-in failed. Please try again.');
      setReceiptId(null);
    }
  }

  async function finishSession(accessToken: string, refreshToken?: string, expiresIn?: number, user?: { id: string; email: string; email_verified: boolean }) {
    await applyArloSession({
      access_token: accessToken,
      refresh_token: refreshToken,
      expires_in: expiresIn,
      user,
    });
    router.replace(redirectTo.startsWith('/') ? redirectTo : '/dashboard');
  }

  async function handleLogin(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setReceiptId(null);
    try {
      const res = await arloSignIn(email.trim(), password);
      if (res.mfa_required && res.challenge_token) {
        setChallengeToken(res.challenge_token);
        setStep('mfa_verify');
        return;
      }
      if (res.mfa_enrollment_required && res.challenge_token) {
        setChallengeToken(res.challenge_token);
        const setup = await arloBeginRequiredMfaEnrollment(res.challenge_token);
        setEnrollData(setup);
        setStep('mfa_enroll_required');
        return;
      }
      if (res.access_token) {
        await finishSession(res.access_token, res.refresh_token, res.expires_in, res.user);
      } else {
        setError('Unexpected response from Arlo Auth. Please try again.');
      }
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyMfa(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const res = await arloVerifyMfaLogin(challengeToken, mfaCode.trim());
      await finishSession(res.access_token, res.refresh_token, res.expires_in, res.user);
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function handleCompleteRequiredEnroll(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const res = await arloCompleteRequiredMfaEnrollment(challengeToken, mfaCode.trim());
      if (res.recovery_codes?.length) {
        setRecoveryCodes(res.recovery_codes);
        await applyArloSession(res);
      } else {
        await finishSession(res.access_token, res.refresh_token, res.expires_in, res.user);
      }
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function handleOAuth(provider: 'google' | 'github') {
    setError('');
    setReceiptId(null);
    try {
      await arloStartOAuth(provider);
    } catch (err) {
      showError(err);
    }
  }

  if (recoveryCodes) {
    return (
      <div className="space-y-4">
        <h2 className="text-2xl font-bold text-gray-900">Save your recovery codes</h2>
        <p className="text-sm text-gray-600">Two-factor authentication is now enabled. Each code works once.</p>
        <div className="grid grid-cols-2 gap-2 rounded-xl border border-gray-200 bg-gray-50 p-4 font-mono text-sm text-gray-900">
          {recoveryCodes.map((c) => <div key={c}>{c}</div>)}
        </div>
        <button
          type="button"
          onClick={() => router.replace(redirectTo.startsWith('/') ? redirectTo : '/dashboard')}
          className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer"
        >
          Continue to Dashboard
        </button>
      </div>
    );
  }

  return (
    <div className="w-full space-y-5">
      <div className="text-center">
        <h2 className="text-2xl font-bold text-gray-900 tracking-tight">Welcome back to Sandesh AI</h2>
        <p className="text-sm text-gray-500 mt-1">Secured by Arlo Auth · Email, OAuth PKCE & TOTP 2FA</p>
      </div>

      {!ARLO_ENABLED && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          Set <code>NEXT_PUBLIC_ARLO_API_URL</code> and <code>NEXT_PUBLIC_ARLO_CLIENT_ID</code> to connect live Arlo Auth.
          {DEMO_MODE && (
            <>
              {' '}
              <Link href="/dashboard" className="font-semibold underline">Open Demo Dashboard →</Link>
            </>
          )}
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700 space-y-1">
          <div>{error}</div>
          {receiptId && <div className="font-mono text-[11px] text-red-500">Receipt: {receiptId}</div>}
        </div>
      )}

      {step === 'credentials' && (
        <>
          <div className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => handleOAuth('google')}
              className="h-11 rounded-xl border border-gray-200 bg-white text-sm font-medium text-gray-800 hover:bg-gray-50 shadow-sm cursor-pointer"
            >
              Google
            </button>
            <button
              type="button"
              onClick={() => handleOAuth('github')}
              className="h-11 rounded-xl border border-gray-200 bg-white text-sm font-medium text-gray-800 hover:bg-gray-50 shadow-sm cursor-pointer"
            >
              GitHub
            </button>
          </div>

          <div className="flex items-center gap-3 text-xs text-gray-400">
            <div className="h-px flex-1 bg-gray-200" />
            <span>OR CONTINUE WITH EMAIL</span>
            <div className="h-px flex-1 bg-gray-200" />
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <div>
              <label className="block text-[13px] font-medium text-gray-700 mb-1">Work email</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@company.com"
                className="w-full h-11 px-3.5 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-[13px] font-medium text-gray-700">Password</label>
                <Link href="/forgot-password" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
                  Forgot password?
                </Link>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
                className="w-full h-11 px-3.5 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full h-11 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm shadow-md shadow-indigo-500/20 disabled:opacity-50 cursor-pointer"
            >
              {busy ? 'Signing in...' : 'Sign in'}
            </button>
          </form>

          <p className="text-center text-sm text-gray-500">
            Don&apos;t have an account?{' '}
            <Link href="/sign-up" className="font-semibold text-indigo-600 hover:text-indigo-700">
              Create account
            </Link>
          </p>
        </>
      )}

      {step === 'mfa_verify' && (
        <form onSubmit={handleVerifyMfa} className="space-y-4">
          <div className="text-sm text-gray-600">Enter the 6-digit code from your authenticator app or a recovery code.</div>
          <input
            type="text"
            required
            value={mfaCode}
            onChange={(e) => setMfaCode(e.target.value)}
            placeholder="123456"
            className="w-full h-12 px-4 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 font-mono text-center text-lg tracking-widest"
          />
          <button type="submit" disabled={busy} className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer">
            {busy ? 'Verifying...' : 'Verify & Sign In'}
          </button>
          <button type="button" onClick={() => setStep('credentials')} className="w-full text-sm text-gray-500 hover:text-gray-700 cursor-pointer">
            ← Back to sign in
          </button>
        </form>
      )}

      {step === 'mfa_enroll_required' && enrollData && (
        <form onSubmit={handleCompleteRequiredEnroll} className="space-y-4">
          <div className="text-sm text-gray-700">
            Two-factor authentication is required. Add this setup key to your authenticator app, then enter the 6-digit code.
          </div>
          <div className="rounded-xl border border-gray-200 bg-gray-50 p-3 font-mono text-xs break-all text-gray-900">
            <div className="text-gray-500 mb-1">Secret key:</div>
            <div className="font-bold">{enrollData.secret}</div>
          </div>
          <input
            type="text"
            required
            value={mfaCode}
            onChange={(e) => setMfaCode(e.target.value)}
            placeholder="6-digit authenticator code"
            className="w-full h-12 px-4 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 font-mono text-center text-lg tracking-widest"
          />
          <button type="submit" disabled={busy} className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer">
            {busy ? 'Enabling 2FA...' : 'Enable 2FA & Sign In'}
          </button>
        </form>
      )}
    </div>
  );
}

export default function SignInPage() {
  return (
    <Suspense fallback={<div className="text-center text-sm text-gray-400">Loading...</div>}>
      <SignInForm />
    </Suspense>
  );
}
