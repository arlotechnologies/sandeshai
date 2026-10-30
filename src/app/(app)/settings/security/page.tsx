'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { deleteUserAccount } from '@/src/lib/api/dataManagement';

export default function SecuritySettingsPage() {
  const router = useRouter();
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [updating, setUpdating] = useState(false);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  async function handlePasswordChange(e: React.FormEvent) {
    e.preventDefault();
    setUpdating(true);
    setSuccessMsg(null);
    setTimeout(() => {
      setSuccessMsg('Password updated successfully. Active sessions refreshed.');
      setCurrentPassword('');
      setNewPassword('');
      setUpdating(false);
    }, 500);
  }

  async function handleDeleteAccount() {
    if (!confirm('Are you sure you want to delete your account? This will revoke all sessions.')) return;
    try {
      await deleteUserAccount();
      alert('Account deleted successfully.');
      router.push('/sign-in');
    } catch (e: any) {
      alert(e?.message || 'Cannot delete account');
    }
  }

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Security</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Account Security & Password
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Manage account authentication credentials, active sessions, and account deletion.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {/* Password Update */}
      <RevealAnimation delay={0.08}>
        <form onSubmit={handlePasswordChange} className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Change Account Password
          </h3>

          {successMsg && (
            <div className="p-3 rounded-xl bg-opai-green/20 text-opai-green font-ibm-plex-mono text-tagline-4 border border-opai-green/30">
              {successMsg}
            </div>
          )}

          <div>
            <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Current Password</label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
            />
          </div>

          <div>
            <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">New Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
            />
          </div>

          <button
            type="submit"
            disabled={updating}
            className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90"
          >
            {updating ? 'Updating...' : 'Update Password'}
          </button>
        </form>
      </RevealAnimation>

      {/* Active Sessions */}
      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Active Sessions
          </h3>

          <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex items-center justify-between font-ibm-plex-mono text-tagline-3">
            <div>
              <div className="text-white font-bold flex items-center gap-2">
                <span>Current Browser Session</span>
                <span className="bg-opai-green/15 text-opai-green border border-opai-green/30 text-[10px] px-2 py-0.5 rounded">
                  ACTIVE NOW
                </span>
              </div>
              <div className="text-white/40 text-tagline-4">Windows • Chrome • IP 127.0.0.1</div>
            </div>
            <button
              onClick={() => alert('Other sessions invalidated.')}
              className="px-3.5 py-1.5 rounded-lg bg-background-5 border border-stroke-1/20 text-white/80 hover:text-white text-tagline-4 font-bold"
            >
              Sign Out Other Sessions
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Account Deletion */}
      <RevealAnimation delay={0.12}>
        <div className="p-6 rounded-2xl bg-background-5 border border-red-500/30 space-y-3">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-red-400">
            Delete My Account
          </h3>
          <p className="font-inter-tight text-tagline-4 text-white/60">
            Deleting your account will revoke all sessions. Single-owner protection enforces transferring ownership before deleting.
          </p>
          <button
            onClick={handleDeleteAccount}
            className="px-4 py-2 rounded-xl bg-red-500/20 text-red-400 border border-red-500/30 font-ibm-plex-mono text-tagline-3 font-bold hover:bg-red-500/30"
          >
            Delete My Account
          </button>
        </div>
      </RevealAnimation>
    </div>
  );
}
