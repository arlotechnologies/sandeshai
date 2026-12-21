'use client';

import { Suspense, useEffect, useState } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { apiRequest } from '@/src/lib/api/client';
import { resolveActiveWorkspaceId, setLocalSession, getLocalSession } from '@/src/lib/auth-helpers';

function AcceptInviteContent() {
  const router = useRouter();
  const params = useSearchParams();
  const token = params.get('token') || '';
  const [status, setStatus] = useState<'idle' | 'accepting' | 'done' | 'error'>('idle');
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (!token) {
      setStatus('error');
      setMessage('Missing invitation token.');
    }
  }, [token]);

  const handleAccept = async () => {
    if (!token) return;
    try {
      setStatus('accepting');
      const res = await apiRequest<{ success: boolean; organization_id: string; role: string; message: string }>(
        '/invitations/accept',
        {
          method: 'POST',
          body: JSON.stringify({ token }),
        }
      );
      const current = getLocalSession();
      const wsId = await resolveActiveWorkspaceId().catch(() => '');
      setLocalSession({
        id: current?.id || 'invited-user',
        email: current?.email || '',
        name: current?.name || null,
        organizationId: res.organization_id,
        workspaceId: wsId || current?.workspaceId,
      });
      setStatus('done');
      setMessage(`Invitation accepted! Role assigned: ${res.role}.`);
    } catch (err: unknown) {
      setStatus('error');
      setMessage(err instanceof Error ? err.message : 'Failed to accept invitation.');
    }
  };

  return (
    <div className="min-h-screen bg-[#090b10] text-white flex items-center justify-center p-6">
      <div className="max-w-md w-full rounded-2xl border border-white/10 bg-[#0f131a] p-8 space-y-5 text-center">
        <h1 className="font-instrument-serif text-3xl text-white">Team Invitation</h1>
        {status === 'idle' && (
          <>
            <p className="text-sm text-white/60">
              You have been invited to join an organization on Sandesh AI.
            </p>
            <button
              type="button"
              onClick={handleAccept}
              className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-sm font-semibold hover:opacity-90 cursor-pointer"
            >
              Accept Invitation
            </button>
          </>
        )}
        {status === 'accepting' && <p className="text-sm text-white/60 font-ibm-plex-mono">Accepting invitation...</p>}
        {status === 'done' && (
          <>
            <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-sm">
              {message}
            </div>
            <button
              type="button"
              onClick={() => router.push('/dashboard')}
              className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-sm font-semibold cursor-pointer"
            >
              Open Dashboard →
            </button>
          </>
        )}
        {status === 'error' && (
          <>
            <div className="p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-rose-300 text-sm">
              {message}
            </div>
            <Link href="/sign-in" className="inline-block text-sm text-opai-cyan underline">
              Go to Sign In
            </Link>
          </>
        )}
      </div>
    </div>
  );
}

export default function AcceptInvitePage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-[#090b10]" />}>
      <AcceptInviteContent />
    </Suspense>
  );
}
