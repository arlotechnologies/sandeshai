'use client';

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { FormEvent, useEffect, useState } from 'react';
import { useArloAuth } from '@/src/context/ArloAuthContext';
import {
  ARLO_ENABLED,
  ArloAuthError,
  arloResendVerification,
  arloSignUp,
  arloStartOAuth,
  arloVerifyEmail,
} from '@/src/lib/arlo-auth';
import { DEMO_MODE } from '@/src/lib/demo';

export default function SignUpPage() {
  const router = useRouter();
  const { applyArloSession } = useArloAuth();

  const [step, setStep] = useState<'register' | 'verify'>('register');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [cooldown, setCooldown] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [receiptId, setReceiptId] = useState<string | null>(null);

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  function showError(err: unknown) {
    if (err instanceof ArloAuthError) {
      setError(err.message);
      setReceiptId(err.receiptId);
    } else {
      setError(err instanceof Error ? err.message : 'Request failed. Please try again.');
      setReceiptId(null);
    }
  }

  async function handleSignUp(e: FormEvent) {
    e.preventDefault();
    if (password.length < 12) {
      setError('Password must be between 12 and 128 characters (Arlo Auth policy).');
      return;
    }
    setBusy(true);
    setError('');
    setNotice('');
    setReceiptId(null);
    try {
      await arloSignUp(email.trim(), password);
      setStep('verify');
      setCooldown(30);
      setNotice('Check your inbox for the verification code.');
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function handleVerify(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    setReceiptId(null);
    try {
      const res = await arloVerifyEmail(email.trim(), code.trim());
      if (res.access_token) {
        await applyArloSession({
          access_token: res.access_token,
          refresh_token: res.refresh_token,
          expires_in: res.expires_in,
          user: res.user,
        });
        router.replace('/dashboard');
      } else if (res.mfa_required || res.mfa_enrollment_required) {
        router.replace('/sign-in');
      } else {
        setNotice('Email verified. You can now sign in.');
        router.replace('/sign-in');
      }
    } catch (err) {
      showError(err);
    } finally {
      setBusy(false);
    }
  }

  async function handleResend() {
    if (cooldown > 0) return;
    setError('');
    try {
      await arloResendVerification(email.trim());
      setCooldown(30);
      setNotice('A fresh verification code has been sent.');
    } catch (err) {
      showError(err);
    }
  }

  return (
    <div className="w-full space-y-5">
      <div className="text-center">
        <h2 className="text-2xl font-bold text-gray-900 tracking-tight">Create your Sandesh AI workspace</h2>
        <p className="text-sm text-gray-500 mt-1">Powered by Arlo Auth · Verified email, OAuth PKCE & TOTP 2FA</p>
      </div>

      {!ARLO_ENABLED && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          Set <code>NEXT_PUBLIC_ARLO_API_URL</code> and <code>NEXT_PUBLIC_ARLO_CLIENT_ID</code> to enable live Arlo Auth sign-up.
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
      {notice && <div className="rounded-xl border border-green-200 bg-green-50 p-3 text-sm text-green-700">{notice}</div>}

      {step === 'register' ? (
        <>
          <div className="grid grid-cols-2 gap-3">
            <button type="button" onClick={() => arloStartOAuth('google').catch(showError)} className="h-11 rounded-xl border border-gray-200 bg-white text-sm font-medium text-gray-800 hover:bg-gray-50 shadow-sm cursor-pointer">
              Google
            </button>
            <button type="button" onClick={() => arloStartOAuth('github').catch(showError)} className="h-11 rounded-xl border border-gray-200 bg-white text-sm font-medium text-gray-800 hover:bg-gray-50 shadow-sm cursor-pointer">
              GitHub
            </button>
          </div>

          <div className="flex items-center gap-3 text-xs text-gray-400">
            <div className="h-px flex-1 bg-gray-200" />
            <span>OR SIGN UP WITH EMAIL</span>
            <div className="h-px flex-1 bg-gray-200" />
          </div>

          <form onSubmit={handleSignUp} className="space-y-4">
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
              <label className="block text-[13px] font-medium text-gray-700 mb-1">Password (12–128 characters)</label>
              <input
                type="password"
                required
                minLength={12}
                maxLength={128}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Create a strong password"
                className="w-full h-11 px-3.5 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 focus:border-indigo-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500/15"
              />
            </div>

            <button
              type="submit"
              disabled={busy}
              className="w-full h-11 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm shadow-md shadow-indigo-500/20 disabled:opacity-50 cursor-pointer"
            >
              {busy ? 'Creating account...' : 'Create account'}
            </button>
          </form>

          <p className="text-center text-sm text-gray-500">
            Already have an account?{' '}
            <Link href="/sign-in" className="font-semibold text-indigo-600 hover:text-indigo-700">
              Sign in
            </Link>
          </p>
        </>
      ) : (
        <form onSubmit={handleVerify} className="space-y-4">
          <div className="text-sm text-gray-600">
            We sent a verification code to <strong>{email}</strong>. Enter it below to activate your workspace.
          </div>
          <input
            type="text"
            required
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="Verification code"
            className="w-full h-12 px-4 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 font-mono text-center text-lg tracking-widest"
          />
          <button type="submit" disabled={busy} className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer">
            {busy ? 'Verifying...' : 'Verify email & Continue'}
          </button>
          <div className="flex items-center justify-between text-xs">
            <button type="button" onClick={() => setStep('register')} className="text-gray-500 hover:text-gray-700 cursor-pointer">
              ← Change email
            </button>
            <button type="button" disabled={cooldown > 0} onClick={handleResend} className="font-semibold text-indigo-600 disabled:text-gray-400 cursor-pointer">
              {cooldown > 0 ? `Resend code (${cooldown}s)` : 'Resend code'}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
