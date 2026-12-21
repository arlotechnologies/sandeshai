'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';
import {
  addDomain, deleteDomain, directReadiness, listDomains, rotateDomainDkim, SendingDomain, ReadinessCheck, updateDomain, verifyDomain,
} from '@/src/lib/api/emailPlatform';

const badge = (ok: boolean, label: string) => (
  <span className={`px-2 py-0.5 rounded-md text-tagline-4 font-bold border ${ok ? 'bg-opai-green/15 text-opai-green border-opai-green/30' : 'bg-white/5 text-white/50 border-stroke-1/20'}`}>
    {ok ? '✓' : '○'} {label}
  </span>
);

export default function DomainsPage() {
  const workspaceId = getActiveWorkspaceId();
  const [domains, setDomains] = useState<SendingDomain[]>([]);
  const [loading, setLoading] = useState(true);
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [readiness, setReadiness] = useState<{ ready: boolean; checks: ReadinessCheck[] } | null>(null);

  async function load() {
    try {
      setDomains(await listDomains(workspaceId));
    } catch (e: any) {
      setError(e?.message || 'Could not load domains');
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => { load(); }, []);

  async function run(id: string, fn: () => Promise<unknown>) {
    setBusy(id); setError('');
    try { await fn(); await load(); } catch (e: any) { setError(e?.message || 'Request failed'); } finally { setBusy(null); }
  }

  async function add() {
    if (!name.trim()) return;
    setError('');
    try {
      const d = await addDomain(workspaceId, name.trim());
      setName(''); setOpen(d.id); await load();
    } catch (e: any) { setError(e?.message || 'Could not add domain'); }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="border-b border-stroke-1/10 pb-6">
          <h2 className="font-instrument-serif text-3xl text-white font-normal">Sending Domains</h2>
          <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
            Bring your own domain: publish the DNS records, verify, and send DKIM-signed mail from any address on it.
          </p>
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.08}>
        <div>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 flex flex-col sm:flex-row gap-3">
          <input value={name} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && add()}
            placeholder="mail.yourcompany.com" className="flex-1 px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3" />
          <button onClick={add} className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer">+ Add domain</button>
        </div>
        {error && <div className="mt-3 p-3 rounded-xl bg-red-500/15 text-red-300 border border-red-500/30 font-ibm-plex-mono text-tagline-4">{error}</div>}
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.1}>
        <div className="space-y-4">
          {loading ? <div className="py-8 text-center text-white/40 font-ibm-plex-mono">Loading domains...</div>
            : domains.length === 0 ? <div className="py-12 text-center text-white/40 font-ibm-plex-mono border border-dashed border-stroke-1/20 rounded-xl">No domains yet. Add one above to get your DNS records.</div>
            : domains.map((d) => (
              <div key={d.id} className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 font-ibm-plex-mono text-tagline-3">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
                  <div className="space-y-2">
                    <div className="flex items-center gap-3">
                      <span className="font-inter-tight text-tagline-1 font-bold text-white">{d.name}</span>
                      <span className={`px-2.5 py-0.5 rounded-md text-tagline-4 font-bold border ${d.status === 'VERIFIED' ? 'bg-opai-green/15 text-opai-green border-opai-green/30' : 'bg-amber-500/15 text-amber-300 border-amber-500/30'}`}>{d.status}</span>
                    </div>
                    <div className="flex flex-wrap gap-2">{badge(d.spf_verified, 'SPF')}{badge(d.dkim_verified, 'DKIM')}{badge(d.dmarc_verified, 'DMARC')}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <button onClick={() => setOpen(open === d.id ? null : d.id)} className="px-3.5 py-1.5 rounded-lg bg-background-6 text-white/70 hover:text-white text-tagline-4 font-bold">{open === d.id ? 'Hide DNS' : 'DNS records'}</button>
                    <button disabled={busy === d.id} onClick={() => run(d.id, () => verifyDomain(d.id))} className="px-3.5 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 hover:bg-opai-cyan/30 text-tagline-4 font-bold">{busy === d.id ? 'Checking...' : 'Verify now'}</button>
                    <button disabled={busy === d.id} onClick={() => { setOpen(d.id); run(d.id, () => rotateDomainDkim(d.id)); }} className="px-3.5 py-1.5 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/30 hover:bg-amber-500/30 text-tagline-4 font-bold">Rotate DKIM</button>
                    <button onClick={() => confirm(`Delete ${d.name}?`) && run(d.id, () => deleteDomain(d.id))} className="px-3.5 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 hover:bg-red-500/30 text-tagline-4 font-bold">Delete</button>
                  </div>
                </div>

                {open === d.id && Array.isArray(d.records) && (
                  <div className="space-y-2">
                    {d.records.map((r, i) => (
                      <div key={i} className="p-3 rounded-lg bg-background-6 text-tagline-4 space-y-1">
                        <div className="text-white font-bold">{String(r.purpose)} <span className="text-white/40 font-normal">({r.type}{r.required === 'false' ? ', recommended' : ''})</span></div>
                        <div className="text-white/50">Host: <span className="text-opai-cyan break-all">{String(r.name)}</span></div>
                        <div className="text-white/50">Value: <span className="text-white/90 break-all">{String(r.value)}</span></div>
                      </div>
                    ))}
                    <p className="text-white/40 text-tagline-4">DNS changes can take minutes to hours to propagate; Verify is safe to repeat.</p>
                  </div>
                )}

                {d.status === 'VERIFIED' && (
                  <div className="grid sm:grid-cols-3 gap-3 pt-3 border-t border-stroke-1/10 text-tagline-4">
                    <label className="space-y-1"><span className="text-white/50">Delivery engine</span>
                      <select value={d.transport} onChange={(e) => run(d.id, () => updateDomain(d.id, { transport: e.target.value }))} className="w-full px-2 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white">
                        <option value="relay">Relay provider</option><option value="direct">Own engine (direct to MX)</option>
                      </select></label>
                    <label className="space-y-1"><span className="text-white/50">Daily limit (0 = none)</span>
                      <input type="number" min={0} defaultValue={d.daily_limit ?? 0} onBlur={(e) => run(d.id, () => updateDomain(d.id, { daily_limit: Number(e.target.value) || 0 }))} className="w-full px-2 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white" /></label>
                    <div className="space-y-1"><span className="text-white/50">Warm-up</span>
                      <div className="flex items-center gap-2">
                        <button onClick={() => run(d.id, () => updateDomain(d.id, { warmup: !d.warmup_started_at }))} className="px-3 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white hover:border-opai-purple">{d.warmup_started_at ? 'Stop warm-up' : 'Start warm-up'}</button>
                        <span className="text-white/60">{d.warmup_day ? `Day ${d.warmup_day}` : ''}{d.effective_daily_cap ? ` · ${d.effective_daily_cap.toLocaleString()}/day` : ' · no cap'}</span>
                      </div></div>
                  </div>
                )}
              </div>
            ))}
        </div>
      </RevealAnimation>

      <RevealAnimation delay={0.12}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <div className="flex items-center justify-between">
            <h4 className="font-bold text-white text-tagline-3">Own-engine readiness</h4>
            <button onClick={async () => { setReadiness(null); try { setReadiness(await directReadiness()); } catch (e: any) { setError(e?.message || 'Check failed'); } }} className="px-3.5 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-bold">Run checks</button>
          </div>
          <p className="text-white/50">Sending without a relay needs outbound port 25, a matching reverse-DNS record, a clean IP and a bounce domain.</p>
          {readiness && (<div className="space-y-1.5">
            <div className={readiness.ready ? 'text-opai-green font-bold' : 'text-amber-300 font-bold'}>{readiness.ready ? 'Ready to send directly' : 'Not ready yet'}</div>
            {readiness.checks.map((c) => (<div key={c.name} className="flex gap-2"><span className={c.ok ? 'text-opai-green' : 'text-red-400'}>{c.ok ? '✓' : '✗'}</span><span className="text-white/80">{c.name}:</span><span className="text-white/50">{c.detail}</span></div>))}
          </div>)}
        </div>
      </RevealAnimation>
    </div>
  );
}
