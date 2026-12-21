'use client';

import { Fragment, useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { EmailLog, EmailStats, cancelEmailLog, emailEvents, emailStats, listEmailLogs, resendEmailLog } from '@/src/lib/api/emailPlatform';

function formatTimestamp(ts?: string | null) {
  if (!ts) return '';
  const hasTz = /[zZ]|[+-]\d\d:\d\d$/.test(ts);
  const d = new Date(hasTz ? ts : `${ts}Z`);
  return Number.isNaN(d.getTime()) ? ts : d.toLocaleString();
}

const STATUSES = ['', 'QUEUED', 'SCHEDULED', 'SENDING', 'SENT', 'DELIVERED', 'BOUNCED', 'FAILED', 'CANCELLED'];
const tone: Record<string, string> = {
  SENT: 'text-opai-green', DELIVERED: 'text-opai-green', BOUNCED: 'text-red-400', FAILED: 'text-red-400', CANCELLED: 'text-white/50', QUEUED: 'text-amber-300', SCHEDULED: 'text-opai-purple', SENDING: 'text-opai-cyan',
};

function Stat({ label, value, warn }: { label: string; value: string | number; warn?: boolean }) {
  return (
    <div className="p-4 rounded-xl bg-background-5 border border-stroke-1/10">
      <div className="text-white/50 text-tagline-4 font-ibm-plex-mono">{label}</div>
      <div className={`text-2xl font-inter-tight font-bold ${warn ? 'text-red-400' : 'text-white'}`}>{value}</div>
    </div>
  );
}

export default function EmailLogsPage() {
  const [workspaceId, setWorkspaceId] = useState('');
  const [logs, setLogs] = useState<EmailLog[]>([]);
  const [stats, setStats] = useState<EmailStats | null>(null);
  const [status, setStatus] = useState('');
  const [q, setQ] = useState('');
  const [days, setDays] = useState(7);
  const [error, setError] = useState('');
  const [selected, setSelected] = useState<string | null>(null);
  const [events, setEvents] = useState<{ type: string; created_at: string }[]>([]);

  async function load() {
    try {
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (wsId && wsId !== workspaceId) setWorkspaceId(wsId);
      if (!wsId) return;
      const [l, s] = await Promise.all([listEmailLogs(wsId, { status, q, limit: 100 }), emailStats(wsId, days)]);
      setLogs(l); setStats(s); setError('');
    } catch (e: unknown) { setError(e instanceof Error ? e.message : 'Could not load email logs'); }
  }
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [status, days, q, workspaceId]);

  async function toggle(id: string) {
    if (selected === id) return setSelected(null);
    setSelected(id);
    try { setEvents(await emailEvents(id)); } catch { setEvents([]); }
  }

  async function handleCancel(id: string) {
    try { await cancelEmailLog(id); await load(); } catch (e: unknown) { setError(e instanceof Error ? e.message : 'Cancel failed'); }
  }

  async function handleResend(id: string) {
    try { await resendEmailLog(id); await load(); } catch (e: unknown) { setError(e instanceof Error ? e.message : 'Resend failed'); }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">Email Logs & Deliverability</h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">Every message sent through the API or campaigns, with its delivery timeline.</p>
          </div>
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="px-3 py-2 rounded-xl bg-background-5 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4">
            {[1, 7, 30, 90].map((d) => <option key={d} value={d}>Last {d} day{d > 1 ? 's' : ''}</option>)}
          </select>
        </div>
      </RevealAnimation>

      {stats && (
        <RevealAnimation delay={0.08}>
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-3">
            <Stat label="Attempted" value={stats.attempted.toLocaleString()} />
            <Stat label="In queue" value={stats.queued.toLocaleString()} />
            <Stat label="Bounce rate" value={`${stats.bounce_rate}%`} warn={stats.bounce_rate > 5} />
            <Stat label="Complaint rate" value={`${stats.complaint_rate}%`} warn={stats.complaint_rate > 0.3} />
            <Stat label="Open rate" value={`${stats.open_rate}%`} />
            <Stat label="Click rate" value={`${stats.click_rate}%`} />
          </div>
        </RevealAnimation>
      )}

      <RevealAnimation delay={0.1}>
        <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex flex-col sm:flex-row gap-3">
            <input value={q} onChange={(e) => setQ(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && load()} placeholder="Search recipient or subject"
              className="flex-1 px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4" />
            <select value={status} onChange={(e) => setStatus(e.target.value)} className="px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4">
              {STATUSES.map((s) => <option key={s} value={s}>{s || 'All statuses'}</option>)}
            </select>
          </div>
          {error && <div className="p-3 rounded-xl bg-red-500/15 text-red-300 border border-red-500/30 font-ibm-plex-mono text-tagline-4">{error}</div>}
          <div className="overflow-x-auto font-ibm-plex-mono text-tagline-4">
            <table className="w-full text-left">
              <thead className="text-white/40"><tr><th className="py-2 pr-3">Status</th><th className="pr-3">To</th><th className="pr-3">Subject</th><th className="pr-3">Opens</th><th className="pr-3">Clicks</th><th>Created</th></tr></thead>
              <tbody>
                {logs.length === 0 && <tr><td colSpan={6} className="py-10 text-center text-white/40">No emails match.</td></tr>}
                {logs.map((l) => (
                  <Fragment key={l.id}>
                    <tr onClick={() => toggle(l.id)} className="border-t border-stroke-1/10 cursor-pointer hover:bg-white/5">
                      <td className={`py-2 pr-3 font-bold ${tone[l.status] || 'text-white'}`}>{l.status}</td>
                      <td className="pr-3 text-white/90 max-w-[200px] truncate">{l.to_email}</td>
                      <td className="pr-3 text-white/70 max-w-[280px] truncate">{l.subject}</td>
                      <td className="pr-3 text-white/70">{l.open_count}</td><td className="pr-3 text-white/70">{l.click_count}</td>
                      <td className="text-white/50">{formatTimestamp(l.created_at)}</td>
                    </tr>
                    {selected === l.id && (
                      <tr className="bg-background-6"><td colSpan={6} className="p-3 space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="text-white/50">From {l.from_email} · attempts {l.attempt_count}{l.category ? ` · ${l.category}` : ''}</div>
                          <div className="flex gap-2">
                            {(l.status === 'QUEUED' || l.status === 'SCHEDULED') && (
                              <button onClick={(e) => { e.stopPropagation(); handleCancel(l.id); }} className="px-2.5 py-1 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/30 font-bold cursor-pointer">
                                Cancel Send
                              </button>
                            )}
                            {l.status !== 'SENDING' && (
                              <button onClick={(e) => { e.stopPropagation(); handleResend(l.id); }} className="px-2.5 py-1 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-bold cursor-pointer">
                                Resend Copy
                              </button>
                            )}
                          </div>
                        </div>
                        {l.failure_message && <div className="text-red-300">{l.failure_code}: {l.failure_message}</div>}
                        {events.length === 0 ? <div className="text-white/40">No events yet.</div> : events.map((e, i) => (
                          <div key={i} className="text-white/80">{formatTimestamp(e.created_at)} — <span className="text-opai-cyan">{e.type}</span></div>))}
                      </td></tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
