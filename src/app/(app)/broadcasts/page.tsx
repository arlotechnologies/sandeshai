'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import {
  AudienceItem,
  BroadcastItem,
  cancelBroadcast,
  createBroadcast,
  deleteBroadcast,
  getBroadcast,
  listAudiences,
  listBroadcasts,
  sendBroadcast,
} from '@/src/lib/api/emailPlatform';

const statusBadge: Record<string, string> = {
  DRAFT: 'bg-white/10 text-white/70 border-stroke-1/20',
  SCHEDULED: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  SENDING: 'bg-opai-cyan/15 text-opai-cyan border-opai-cyan/30',
  SENT: 'bg-opai-green/15 text-opai-green border-opai-green/30',
  CANCELLED: 'bg-red-500/15 text-red-300 border-red-500/30',
};

export default function BroadcastsPage() {
  const [workspaceId, setWorkspaceId] = useState('');
  const [audiences, setAudiences] = useState<AudienceItem[]>([]);
  const [broadcasts, setBroadcasts] = useState<BroadcastItem[]>([]);
  const [selected, setSelected] = useState<BroadcastItem | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [loading, setLoading] = useState(true);

  const [name, setName] = useState('');
  const [audienceId, setAudienceId] = useState('');
  const [fromAddr, setFromAddr] = useState('Sandesh AI <hello@mail.example.com>');
  const [subject, setSubject] = useState('');
  const [html, setHtml] = useState('<p>Hi {{first_name}},</p><p>Here is our latest product update!</p>');
  const [scheduledAt, setScheduledAt] = useState('');
  const [creating, setCreating] = useState(false);

  async function load(ws?: string) {
    try {
      const wsId = ws || workspaceId || (await resolveActiveWorkspaceId());
      if (!wsId) return;
      if (wsId !== workspaceId) setWorkspaceId(wsId);
      const [auds, bcs] = await Promise.all([listAudiences(wsId), listBroadcasts(wsId)]);
      setAudiences(auds);
      setBroadcasts(bcs);
      if (auds.length && !audienceId) setAudienceId(auds[0].id);
      setError('');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load broadcasts');
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!workspaceId || !audienceId) {
      setError('Create an audience first under Audiences.');
      return;
    }
    setCreating(true);
    try {
      const b = await createBroadcast({
        workspace_id: workspaceId,
        audience_id: audienceId,
        name: name.trim(),
        from: fromAddr.trim(),
        subject: subject.trim(),
        html,
        scheduled_at: scheduledAt ? new Date(scheduledAt).toISOString() : undefined,
      });
      setName('');
      setSubject('');
      setScheduledAt('');
      setSelected(b);
      setNotice(`Broadcast "${b.name}" saved as ${b.status}.`);
      await load(workspaceId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not create broadcast');
    } finally {
      setCreating(false);
    }
  }

  async function handleInspect(id: string) {
    if (!workspaceId) return;
    try {
      setSelected(await getBroadcast(id, workspaceId));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Could not fetch broadcast stats');
    }
  }

  async function handleSend(id: string) {
    if (!workspaceId) return;
    try {
      const res = await sendBroadcast(id, workspaceId);
      setNotice(`Broadcast queued: ${res.queued} sent to queue, ${res.suppressed} suppressed.`);
      await Promise.all([load(workspaceId), handleInspect(id)]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to send broadcast');
    }
  }

  async function handleCancel(id: string) {
    if (!workspaceId) return;
    try {
      const res = await cancelBroadcast(id, workspaceId);
      setNotice(`Broadcast cancelled (${res.cancelled_emails} queued emails cancelled).`);
      await Promise.all([load(workspaceId), handleInspect(id)]);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to cancel broadcast');
    }
  }

  async function handleDelete(id: string) {
    if (!workspaceId) return;
    try {
      await deleteBroadcast(id, workspaceId);
      if (selected?.id === id) setSelected(null);
      setNotice('Broadcast deleted.');
      await load(workspaceId);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Failed to delete broadcast');
    }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.04} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-stroke-1/10 pb-6">
          <div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">Broadcasts</h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Resend-style one-off announcements and newsletters to an Audience with automatic unsubscribe headers, tracking, and live stats.
            </p>
          </div>
          <Link href="/audiences" className="px-4 py-2 rounded-xl bg-background-5 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4">
            Manage Audiences →
          </Link>
        </div>
      </RevealAnimation>

      {error && <div className="p-3 rounded-xl bg-red-500/15 border border-red-500/30 text-red-300 font-ibm-plex-mono text-tagline-4">{error}</div>}
      {notice && <div className="p-3 rounded-xl bg-opai-green/15 border border-opai-green/30 text-opai-green font-ibm-plex-mono text-tagline-4">{notice}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <form onSubmit={handleCreate} className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Create Broadcast</h3>
          <input value={name} onChange={(e) => setName(e.target.value)} required placeholder="Broadcast Name (e.g. April Release Notes)" className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
          <select value={audienceId} onChange={(e) => setAudienceId(e.target.value)} required className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white">
            <option value="">Select Audience...</option>
            {audiences.map((a) => (
              <option key={a.id} value={a.id}>{a.name} ({a.contact_count} contacts)</option>
            ))}
          </select>
          <input value={fromAddr} onChange={(e) => setFromAddr(e.target.value)} required placeholder='From: "Acme <news@yourdomain.com>"' className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
          <input value={subject} onChange={(e) => setSubject(e.target.value)} required placeholder="Subject line (supports {{first_name}})" className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
          <textarea rows={5} value={html} onChange={(e) => setHtml(e.target.value)} placeholder="HTML content..." className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
          <label className="block space-y-1">
            <span className="text-white/50">Schedule (optional — leave blank for Draft)</span>
            <input type="datetime-local" value={scheduledAt} onChange={(e) => setScheduledAt(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
          </label>
          <button disabled={creating} type="submit" className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-bold cursor-pointer hover:opacity-90 disabled:opacity-50">
            {creating ? 'Saving...' : scheduledAt ? 'Schedule Broadcast' : 'Save Draft Broadcast'}
          </button>
        </form>

        <div className="space-y-4">
          <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Broadcasts</h3>
            {loading ? (
              <div className="py-8 text-center text-white/40">Loading...</div>
            ) : broadcasts.length === 0 ? (
              <div className="py-8 text-center text-white/40">No broadcasts yet.</div>
            ) : (
              broadcasts.map((b) => (
                <div key={b.id} className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <button type="button" onClick={() => handleInspect(b.id)} className="font-inter-tight text-tagline-3 font-bold text-white hover:text-opai-cyan cursor-pointer text-left">
                      {b.name}
                    </button>
                    <span className={`px-2 py-0.5 rounded border text-xs font-bold ${statusBadge[b.status] || statusBadge.DRAFT}`}>{b.status}</span>
                  </div>
                  <div className="text-white/60 truncate">{b.subject}</div>
                  <div className="text-white/40">
                    Queued: {b.queued_count} · Suppressed: {b.suppressed_count} · Total: {b.total_recipients}
                  </div>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {(b.status === 'DRAFT' || b.status === 'SCHEDULED') && (
                      <button type="button" onClick={() => handleSend(b.id)} className="px-3 py-1 rounded-lg bg-opai-green/20 text-opai-green border border-opai-green/30 font-bold cursor-pointer">
                        Send Now
                      </button>
                    )}
                    {(b.status === 'SCHEDULED' || b.status === 'SENDING') && (
                      <button type="button" onClick={() => handleCancel(b.id)} className="px-3 py-1 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/30 font-bold cursor-pointer">
                        Cancel
                      </button>
                    )}
                    <button type="button" onClick={() => handleDelete(b.id)} className="px-3 py-1 rounded-lg bg-red-500/15 text-red-400 border border-red-500/30 font-bold cursor-pointer">
                      Delete
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          {selected && selected.stats && (
            <div className="p-5 rounded-2xl bg-background-5 border border-opai-cyan/30 space-y-2 font-ibm-plex-mono text-tagline-4">
              <div className="text-opai-cyan font-bold">Live Stats: {selected.name}</div>
              <div className="grid grid-cols-3 gap-2 text-white">
                <div className="p-2 rounded-lg bg-background-6">Opens: <b>{selected.stats.opens}</b></div>
                <div className="p-2 rounded-lg bg-background-6">Clicks: <b>{selected.stats.clicks}</b></div>
                <div className="p-2 rounded-lg bg-background-6">Queued: <b>{selected.stats.by_status?.QUEUED || 0}</b></div>
                <div className="p-2 rounded-lg bg-background-6">Sent: <b>{(selected.stats.by_status?.SENT || 0) + (selected.stats.by_status?.DELIVERED || 0)}</b></div>
                <div className="p-2 rounded-lg bg-background-6">Bounced: <b>{selected.stats.by_status?.BOUNCED || 0}</b></div>
                <div className="p-2 rounded-lg bg-background-6">Failed: <b>{selected.stats.by_status?.FAILED || 0}</b></div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
