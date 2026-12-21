'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { useArloAuth } from '@/src/context/ArloAuthContext';
import { useToast } from '@/src/context/ToastContext';
import {
  ArloDeviceSession,
  ArloMfaEnrollment,
  ArloMfaStatus,
  arloDisableMfa,
  arloEnableMfa,
  arloEnrollMfa,
  arloGetMfaStatus,
  arloListSessions,
  arloRegenerateMfaRecoveryCodes,
  arloRevokeOtherSessions,
  arloRevokeSession,
} from '@/src/lib/arlo-auth';
import { apiRequest } from '@/src/lib/api/client';
import { deleteUserAccount } from '@/src/lib/api/dataManagement';
import { clearLocalSession, setToken } from '@/src/lib/auth-helpers';

export default function SecuritySettingsPage() {
  const router = useRouter();
  const toast = useToast();
  const { user, accessToken } = useArloAuth();
  const isArlo = user?.provider === 'arlo' && Boolean(accessToken);

  // Local password change
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [updating, setUpdating] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // ArloAuth TOTP MFA & Devices
  const [mfaStatus, setMfaStatus] = useState<ArloMfaStatus | null>(null);
  const [enrollData, setEnrollData] = useState<ArloMfaEnrollment | null>(null);
  const [mfaPassword, setMfaPassword] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null);
  const [devices, setDevices] = useState<ArloDeviceSession[]>([]);

  async function loadArloSecurity() {
    if (!isArlo || !accessToken) return;
    try {
      const [st, sess] = await Promise.all([
        arloGetMfaStatus(accessToken).catch(() => null),
        arloListSessions(accessToken).catch(() => []),
      ]);
      if (st) setMfaStatus(st);
      const list = Array.isArray(sess) ? sess : sess?.sessions || sess?.items || [];
      setDevices(list);
    } catch {
      // handled per-call
    }
  }

  useEffect(() => {
    loadArloSecurity();
  }, [isArlo, accessToken]);

  async function handleStartMfaEnroll() {
    if (!accessToken) return;
    try {
      const res = await arloEnrollMfa(accessToken, mfaPassword || undefined);
      setEnrollData(res);
      setMfaPassword('');
      toast.success('2FA setup started', 'Add the secret key to your authenticator app.');
    } catch (e: unknown) {
      toast.error('Cannot start 2FA enrollment', e instanceof Error ? e.message : 'Enter your password if your sign-in is over 10 minutes old.');
    }
  }

  async function handleEnableMfa() {
    if (!accessToken) return;
    try {
      const res = await arloEnableMfa(accessToken, mfaCode.trim());
      setRecoveryCodes(res.recovery_codes || []);
      setEnrollData(null);
      setMfaCode('');
      await loadArloSecurity();
      toast.success('Two-factor authentication enabled');
    } catch (e: unknown) {
      toast.error('Invalid code', e instanceof Error ? e.message : 'Could not enable 2FA.');
    }
  }

  async function handleRegenCodes() {
    if (!accessToken) return;
    try {
      const res = await arloRegenerateMfaRecoveryCodes(accessToken, mfaCode.trim());
      setRecoveryCodes(res.recovery_codes || []);
      setMfaCode('');
      await loadArloSecurity();
      toast.success('New recovery codes generated');
    } catch (e: unknown) {
      toast.error('Failed', e instanceof Error ? e.message : 'Enter your current 6-digit code.');
    }
  }

  async function handleDisableMfa() {
    if (!accessToken) return;
    try {
      await arloDisableMfa(accessToken, mfaCode.trim());
      setMfaCode('');
      setRecoveryCodes(null);
      await loadArloSecurity();
      toast.info('Two-factor authentication disabled');
    } catch (e: unknown) {
      toast.error('Failed', e instanceof Error ? e.message : 'Enter your current 6-digit code.');
    }
  }

  async function handleRevokeDevice(id: string) {
    if (!accessToken) return;
    try {
      await arloRevokeSession(accessToken, id);
      await loadArloSecurity();
      toast.success('Device signed out');
    } catch (e: unknown) {
      toast.error('Failed', e instanceof Error ? e.message : 'Could not revoke device.');
    }
  }

  async function handlePasswordChange(e: React.FormEvent) {
    e.preventDefault();
    setUpdating(true);
    setSuccessMsg(null);
    setErrorMsg(null);
    try {
      const res = await apiRequest<{ message: string }>('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setSuccessMsg(res.message || 'Password updated successfully.');
      setCurrentPassword('');
      setNewPassword('');
      toast.success('Password updated');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to update password.';
      setErrorMsg(msg);
      toast.error('Password update failed', msg);
    } finally {
      setUpdating(false);
    }
  }

  async function handleRevokeSessions() {
    setRevoking(true);
    try {
      if (isArlo && accessToken) {
        await arloRevokeOtherSessions(accessToken);
        await loadArloSecurity();
        toast.success('Other Arlo Auth devices signed out');
      } else {
        const res = await apiRequest<{ message: string; access_token?: string }>('/auth/revoke-sessions', { method: 'POST' });
        if (res.access_token) setToken(res.access_token);
        toast.success('Sessions refreshed', res.message);
      }
    } catch (err: unknown) {
      toast.error('Action failed', err instanceof Error ? err.message : 'Could not revoke sessions.');
    } finally {
      setRevoking(false);
    }
  }

  async function handleDeleteAccount() {
    if (!confirm('Are you sure you want to delete your account? This will revoke all sessions.')) return;
    try {
      await deleteUserAccount();
      clearLocalSession();
      toast.info('Account deactivated');
      router.push('/sign-in');
    } catch (e: unknown) {
      toast.error('Cannot delete account', e instanceof Error ? e.message : 'Error');
    }
  }

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Security</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">Account Security, 2FA & Devices</h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Secured by Arlo Auth — manage TOTP two-factor authentication, recovery codes, and active devices.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {isArlo && (
        <RevealAnimation delay={0.07}>
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 font-ibm-plex-mono text-tagline-4">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Two-Factor Authentication (Arlo Auth TOTP)</h3>
              <span className={`px-2.5 py-0.5 rounded border text-xs font-bold ${mfaStatus?.enabled ? 'bg-opai-green/15 text-opai-green border-opai-green/30' : 'bg-white/5 text-white/60 border-stroke-1/20'}`}>
                {mfaStatus?.enabled ? `ENABLED (${mfaStatus.recovery_codes_remaining ?? 0} codes left)` : 'DISABLED'}
              </span>
            </div>

            {recoveryCodes && (
              <div className="p-4 rounded-xl bg-opai-green/10 border border-opai-green/30 space-y-2">
                <div className="text-opai-green font-bold">Save these one-time recovery codes now:</div>
                <div className="grid grid-cols-2 gap-2 text-white">{recoveryCodes.map((c) => <div key={c}>{c}</div>)}</div>
              </div>
            )}

            {!mfaStatus?.enabled && !enrollData && (
              <div className="flex flex-col sm:flex-row gap-3">
                <input
                  type="password"
                  value={mfaPassword}
                  onChange={(e) => setMfaPassword(e.target.value)}
                  placeholder="Password (required if sign-in >10m ago)"
                  className="flex-1 px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
                />
                <button type="button" onClick={handleStartMfaEnroll} className="px-4 py-2 rounded-xl bg-opai-purple text-white font-bold cursor-pointer">
                  Set Up 2FA
                </button>
              </div>
            )}

            {enrollData && (
              <div className="space-y-3 p-4 rounded-xl bg-background-6 border border-stroke-1/15">
                <div className="text-white/70">Add this key to Google Authenticator / 1Password / Authy:</div>
                <div className="text-opai-cyan font-bold break-all">{enrollData.secret}</div>
                <div className="flex gap-2">
                  <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="6-digit code" className="px-3 py-2 rounded-xl bg-background-5 border border-stroke-1/15 text-white" />
                  <button type="button" onClick={handleEnableMfa} className="px-4 py-2 rounded-xl bg-opai-green/20 text-opai-green border border-opai-green/30 font-bold cursor-pointer">
                    Enable 2FA
                  </button>
                </div>
              </div>
            )}

            {mfaStatus?.enabled && (
              <div className="flex flex-wrap gap-2 items-center">
                <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} placeholder="Current 6-digit code" className="px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
                <button type="button" onClick={handleRegenCodes} className="px-3 py-2 rounded-xl bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-bold cursor-pointer">
                  Regenerate Recovery Codes
                </button>
                <button type="button" onClick={handleDisableMfa} className="px-3 py-2 rounded-xl bg-red-500/20 text-red-400 border border-red-500/30 font-bold cursor-pointer">
                  Disable 2FA
                </button>
              </div>
            )}
          </div>
        </RevealAnimation>
      )}

      {!isArlo && (
        <RevealAnimation delay={0.08}>
          <form onSubmit={handlePasswordChange} className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">Change Account Password</h3>
            {successMsg && <div className="p-3 rounded-xl bg-opai-green/20 text-opai-green font-ibm-plex-mono text-tagline-4 border border-opai-green/30">{successMsg}</div>}
            {errorMsg && <div className="p-3 rounded-xl bg-red-500/15 text-red-300 font-ibm-plex-mono text-tagline-4 border border-red-500/30">{errorMsg}</div>}
            <div>
              <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Current Password</label>
              <input type="password" required value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
            </div>
            <div>
              <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">New Password</label>
              <input type="password" required minLength={8} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
            </div>
            <button type="submit" disabled={updating} className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer disabled:opacity-50">
              {updating ? 'Updating...' : 'Update Password'}
            </button>
          </form>
        </RevealAnimation>
      )}

      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Active Sessions & Devices</h3>
            <button type="button" disabled={revoking} onClick={handleRevokeSessions} className="px-3.5 py-1.5 rounded-lg bg-background-6 border border-stroke-1/20 text-white/80 hover:text-white font-ibm-plex-mono text-tagline-4 font-bold cursor-pointer disabled:opacity-50">
              {revoking ? 'Revoking...' : 'Sign Out Other Sessions'}
            </button>
          </div>
          {isArlo && devices.length > 0 ? (
            <div className="space-y-2 font-ibm-plex-mono text-tagline-4">
              {devices.map((d) => (
                <div key={d.id} className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex items-center justify-between gap-3">
                  <div>
                    <div className="text-white font-bold flex items-center gap-2">
                      <span>{d.name || d.user_agent || 'Browser Session'}</span>
                      {d.is_current && <span className="bg-opai-green/15 text-opai-green border border-opai-green/30 text-[10px] px-2 py-0.5 rounded">CURRENT</span>}
                    </div>
                    <div className="text-white/40">{d.ip_address || 'Unknown IP'}</div>
                  </div>
                  {!d.is_current && (
                    <button type="button" onClick={() => handleRevokeDevice(d.id)} className="px-3 py-1 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 font-bold cursor-pointer">
                      Revoke
                    </button>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 font-ibm-plex-mono text-tagline-3">
              <div className="text-white font-bold flex items-center gap-2">
                <span>Current Browser Session</span>
                <span className="bg-opai-green/15 text-opai-green border border-opai-green/30 text-[10px] px-2 py-0.5 rounded">ACTIVE NOW</span>
              </div>
              <div className="text-white/40 text-tagline-4">Authenticated via {user?.provider || 'local'} session</div>
            </div>
          )}
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.12}>
        <div className="p-6 rounded-2xl bg-background-5 border border-red-500/30 space-y-3">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-red-400">Delete My Account</h3>
          <p className="font-inter-tight text-tagline-4 text-white/60">
            Deleting your account will deactivate login and revoke sessions. Single-owner protection enforces transferring ownership before deleting.
          </p>
          <button type="button" onClick={handleDeleteAccount} className="px-4 py-2 rounded-xl bg-red-500/20 text-red-400 border border-red-500/30 font-ibm-plex-mono text-tagline-3 font-bold hover:bg-red-500/30 cursor-pointer">
            Delete My Account
          </button>
        </div>
      </RevealAnimation>
    </div>
  );
}
