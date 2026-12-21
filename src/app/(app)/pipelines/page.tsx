'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { PipelineSnapshot, getPipelineStatus, triggerPipeline } from '@/src/lib/api/emailPlatform';

function formatTs(ts?: string | null) {
  if (!ts) return 'Never';
  const hasTz = /[zZ]|[+-]\d\d:\d\d$/.test(ts);
  const d = new Date(hasTz ? ts : `${ts}Z`);
  return Number.isNaN(d.getTime()) ? ts : d.toLocaleString();
}

const statusTone: Record<string, string> = {
  SUCCESS: 'bg-opai-green/15 text-opai-green border-opai-green/30',
  ERROR: 'bg-red-500/15 text-red-300 border-red-500/30',
  SKIPPED: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  IDLE: 'bg-white/10 text-white/60 border-stroke-1/20',
};

export default function PipelinesPage() {
  const [workspaceId, setWorkspaceId] = useState('');
  const [snapshot, setSnapshot] = useState<PipelineSnapshot | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  async function load() {
    try {
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (wsId && wsId !== workspaceId) setWorkspaceId(wsId);
      setSnapshot(await getPipelineStatus(wsId || undefined));
      setError('');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load pipeline telemetry');
    }
  }

  useEffect(() => {
    load();
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, [workspaceId]);

  async function run(name: string) {
    setBusy(name);
    setNotice('');
    setError('');
    try {
      const res = await triggerPipeline(name, workspaceId || undefined);
      const okCount = res.results.filter((r) => r.status === 'SUCCESS').length;
      setNotice(`Triggered "${name}" — ${okCount}/${res.results.length} pipeline(s) succeeded.`);
      await load();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Pipeline trigger failed');
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.04} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">Engine Pipelines Monitor</h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Live telemetry across campaign scheduling, Resend-style broadcasts, bulk SMTP/DKIM sending, webhooks, IMAP/OAuth sync, AI reply analysis, and daily maintenance.
            </p>
          </div>
          <div className="flex items-center gap-3">
            {snapshot && (
              <span className="px-3 py-1.5 rounded-lg bg-opai-cyan/15 text-opai-cyan border border-opai-cyan/30 font-ibm-plex-mono text-tagline-4 font-bold uppercase">
                Mode: {snapshot.broker_mode}
              </span>
            )}
            <button
              type="button"
              disabled={busy !== null}
              onClick={() => run('all')}
              className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-4 font-bold hover:opacity-90 cursor-pointer disabled:opacity-50"
            >
              {busy === 'all' ? 'Running All...' : 'Run All Pipelines'}
            </button>
          </div>
        </div>
      </RevealAnimation>

      {error && <div className="p-3 rounded-xl bg-red-500/15 border border-red-500/30 text-red-300 font-ibm-plex-mono text-tagline-4">{error}</div>}
      {notice && <div className="p-3 rounded-xl bg-opai-green/15 border border-opai-green/30 text-opai-green font-ibm-plex-mono text-tagline-4">{notice}</div>}

      {snapshot && (
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3 font-ibm-plex-mono">
          {[
            ['Queued', snapshot.queues.emails_queued],
            ['Scheduled', snapshot.queues.emails_scheduled_future],
            ['Sending', snapshot.queues.emails_sending],
            ['Sent 24h', snapshot.queues.emails_sent_24h],
            ['Webhooks Q', snapshot.queues.webhooks_queued],
            ['Unanalyzed', snapshot.queues.emails_unanalyzed],
            ['Broadcasts', (snapshot.queues.broadcasts_scheduled || 0) + (snapshot.queues.broadcasts_sending || 0)],
          ].map(([label, val]) => (
            <div key={String(label)} className="p-4 rounded-xl bg-background-5 border border-stroke-1/10">
              <div className="text-white/40 text-tagline-4">{label}</div>
              <div className="text-2xl font-bold text-white font-inter-tight mt-0.5">{Number(val || 0).toLocaleString()}</div>
            </div>
          ))}
        </div>
      )}

      <div className="space-y-4">
        {!snapshot ? (
          <div className="py-12 text-center text-white/40 font-ibm-plex-mono">Loading engine status...</div>
        ) : (
          snapshot.pipelines.map((p) => (
            <div key={p.name} className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-inter-tight text-tagline-1 font-bold text-white">{p.name}</span>
                    <span className={`px-2 py-0.5 rounded border text-xs font-bold ${statusTone[p.last_status] || statusTone.IDLE}`}>
                      {p.running ? 'RUNNING' : p.last_status}
                    </span>
                    <span className="text-white/40">every {p.cadence_seconds}s</span>
                  </div>
                  <p className="text-white/60 font-inter-tight text-tagline-3">{p.description}</p>
                </div>
                <button
                  type="button"
                  disabled={busy !== null || p.running}
                  onClick={() => run(p.name)}
                  className="px-4 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-bold hover:bg-opai-cyan/30 cursor-pointer disabled:opacity-50 shrink-0"
                >
                  {busy === p.name ? 'Running...' : 'Run Tick'}
                </button>
              </div>
              <div className="flex flex-wrap gap-4 text-white/50">
                <span>Runs: <b className="text-white">{p.run_count}</b></span>
                <span>Last run: <b className="text-white">{formatTs(p.last_run_at)}</b></span>
                <span>Duration: <b className="text-white">{p.last_duration_ms != null ? `${p.last_duration_ms}ms` : '—'}</b></span>
                <span>Trigger: <b className="text-white">{p.last_trigger || '—'}</b></span>
              </div>
              {p.last_error && <div className="p-2 rounded-lg bg-red-500/15 text-red-300 border border-red-500/30">{p.last_error}</div>}
              {p.last_result && (
                <pre className="p-3 rounded-lg bg-background-6 text-white/80 overflow-x-auto text-xs">{JSON.stringify(p.last_result)}</pre>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
}
