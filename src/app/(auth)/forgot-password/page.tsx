'use client';

import Link from 'next/link';
import { FormEvent, useState } from 'react';
import { ArloAuthError, arloConfirmPasswordReset, arloRequestPasswordReset } from '@/src/lib/arlo-auth';

export default function ForgotPasswordPage() {
  const [step, setStep] = useState<'request' | 'confirm' | 'done'>('request');
  const [email, setEmail] = useState('');
  const [code, setCode] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function handleRequest(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await arloRequestPasswordReset(email.trim());
      setStep('confirm');
    } catch (err) {
      setError(err instanceof ArloAuthError ? err.message : 'Failed to request password reset.');
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm(e: FormEvent) {
    e.preventDefault();
    if (newPassword.length < 12) {
      setError('New password must be 12–128 characters.');
      return;
    }
    setBusy(true);
    setError('');
    try {
      await arloConfirmPasswordReset(email.trim(), code.trim(), newPassword);
      setStep('done');
    } catch (err) {
      setError(err instanceof ArloAuthError ? err.message : 'Invalid code or expired reset request.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="w-full space-y-5">
      <div className="text-center">
        <h2 className="text-2xl font-bold text-gray-900">Reset your password</h2>
        <p className="text-sm text-gray-500 mt-1">Arlo Auth signs out all active devices once reset.</p>
      </div>

      {error && <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">{error}</div>}

      {step === 'request' && (
        <form onSubmit={handleRequest} className="space-y-4">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@company.com"
            className="w-full h-11 px-3.5 rounded-xl bg-gray-50 border border-gray-200 text-gray-900"
          />
          <button disabled={busy} type="submit" className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer">
            {busy ? 'Sending code...' : 'Send reset code'}
          </button>
        </form>
      )}

      {step === 'confirm' && (
        <form onSubmit={handleConfirm} className="space-y-4">
          <div className="text-sm text-gray-600">If an account exists for <strong>{email}</strong>, a reset code was sent.</div>
          <input type="text" required value={code} onChange={(e) => setCode(e.target.value)} placeholder="Reset code" className="w-full h-11 px-3.5 rounded-xl bg-gray-50 border border-gray-200 text-gray-900 font-mono" />
          <input type="password" required minLength={12} maxLength={128} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password (12–128 chars)" className="w-full h-11 px-3.5 rounded-xl bg-gray-50 border border-gray-200 text-gray-900" />
          <button disabled={busy} type="submit" className="w-full h-11 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700 cursor-pointer">
            {busy ? 'Resetting...' : 'Reset password'}
          </button>
        </form>
      )}

      {step === 'done' && (
        <div className="space-y-4 text-center">
          <div className="rounded-xl border border-green-200 bg-green-50 p-4 text-sm text-green-700">
            Password updated and all devices signed out.
          </div>
          <Link href="/sign-in" className="inline-block w-full py-2.5 rounded-xl bg-indigo-600 text-white font-semibold hover:bg-indigo-700">
            Sign in with new password
          </Link>
        </div>
      )}

      <p className="text-center text-sm text-gray-500">
        <Link href="/sign-in" className="text-indigo-600 hover:underline font-medium">← Back to sign in</Link>
      </p>
    </div>
  );
}
