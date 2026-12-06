'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { AgentPolicy, ReplyDraft, approveDraft, getAgentPolicy, listDrafts, rejectDraft, saveAgentPolicy } from '@/src/lib/api/emailPlatform';

const MODES: { id: AgentPolicy['mode']; title: string; text: string }[] = [
  { id: 'OFF', title: 'Off', text: 'No drafts are written.' },
  { id: 'APPROVAL', title: 'Approve first', text: 'The agent drafts, you approve or edit before anything is sent.' },
  { id: 'AUTO', title: 'Auto-send safe replies', text: 'Only for the intents you allow, above the confidence bar, within the daily cap.' },
];

export default function AgentPage() {
  const workspaceId = getActiveWorkspaceId();
  const [policy, setPolicy] = useState<AgentPolicy | null>(null);
  const [drafts, setDrafts] = useState<ReplyDraft[]>([]);
  const [filter, setFilter] = useState('PENDING_APPROVAL');
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);

  async function load() {
    try {
      const [p, d] = await Promise.all([getAgentPolicy(workspaceId), listDrafts(workspaceId, filter || undefined)]);
      setPolicy(p); setDrafts(d); setError('');
    } catch (e: any) { setError(e?.message || 'Could not load the agent'); }
  }
  useEffect(() => { load(); }, [filter]);

  async function save(patch: Partial<AgentPolicy>) {
    setError(''); setSaved(false);
    try { setPolicy(await saveAgentPolicy(workspaceId, patch)); setSaved(true); } catch (e: any) { setError(e?.message || 'Could not save'); }
  }
  async function act(id: string, fn: () => Promise<unknown>) {
    try { await fn(); await load(); } catch (e: any) { setError(e?.message || 'Action failed'); }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="border-b border-stroke-1/10 pb-6">
          <h2 className="font-instrument-serif text-3xl text-white font-normal">AI Reply Agent</h2>
          <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">Reads replies, drafts answers from the facts you provide, and escalates anything risky to you.</p>
        </div>
      </RevealAnimation>
      {error && <div className="p-3 rounded-xl bg-red-500/15 text-red-300 border border-red-500/30 font-ibm-plex-mono text-tagline-4">{error}</div>}

      {policy && (
        <RevealAnimation delay={0.08}>
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 font-ibm-plex-mono text-tagline-4">
            <div className="grid md:grid-cols-3 gap-3">
              {MODES.map((m) => (
                <button key={m.id} onClick={() => save({ mode: m.id })} className={`text-left p-4 rounded-xl border ${policy.mode === m.id ? 'border-opai-purple bg-opai-purple/10' : 'border-stroke-1/15 bg-background-6 hover:border-white/30'}`}>
                  <div className="text-white font-bold">{m.title}</div><div className="text-white/50 mt-1">{m.text}</div>
                </button>
              ))}
            </div>
            <label className="block space-y-1"><span className="text-white/60">Company knowledge (what you sell, pricing, FAQs, booking link). The agent may only use these facts.</span>
              <textarea defaultValue={policy.company_context} rows={5} onBlur={(e) => e.target.value !== policy.company_context && save({ company_context: e.target.value })}
                className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" /></label>
            <div className="grid sm:grid-cols-3 gap-3">
              <label className="space-y-1"><span className="text-white/60">Tone</span>
                <input defaultValue={policy.tone} onBlur={(e) => save({ tone: e.target.value })} className="w-full px-2 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white" /></label>
              <label className="space-y-1"><span className="text-white/60">Min confidence ({policy.min_confidence})</span>
                <input type="range" min={0.5} max={1} step={0.05} defaultValue={policy.min_confidence} onMouseUp={(e) => save({ min_confidence: Number((e.target as HTMLInputElement).value) })} className="w-full" /></label>
              <label className="space-y-1"><span className="text-white/60">Max auto-replies / day</span>
                <input type="number" min={0} defaultValue={policy.max_auto_per_day} onBlur={(e) => save({ max_auto_per_day: Number(e.target.value) })} className="w-full px-2 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white" /></label>
            </div>
            <label className="block space-y-1"><span className="text-white/60">Always escalate to a human when the reply mentions (comma separated)</span>
              <input defaultValue={policy.always_escalate_keywords.join(', ')} onBlur={(e) => save({ always_escalate_keywords: e.target.value.split(',').map((s) => s.trim()).filter(Boolean) })}
                className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" /></label>
            {saved && <div className="text-opai-green">Saved.</div>}
          </div>
        </RevealAnimation>
      )}

      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 font-ibm-plex-mono text-tagline-4">
          <div className="flex items-center justify-between">
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Drafts</h3>
            <select value={filter} onChange={(e) => setFilter(e.target.value)} className="px-3 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-white">
              <option value="PENDING_APPROVAL">Waiting for approval</option><option value="SENT">Sent</option><option value="REJECTED">Rejected</option><option value="">All</option>
            </select>
          </div>
          {drafts.length === 0 ? <div className="py-10 text-center text-white/40 border border-dashed border-stroke-1/20 rounded-xl">Nothing here.</div> : drafts.map((d) => (
            <div key={d.id} className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
              <div className="flex flex-wrap items-center gap-3 text-white/60">
                <span className="text-white font-bold">{d.to_email}</span><span>{d.intent}</span>
                {d.confidence != null && <span>{Math.round(d.confidence * 100)}% confident</span>}
                <span className="text-opai-cyan">{d.status}{d.auto_sent ? ' (auto)' : ''}{d.delivery_status ? ` · ${d.delivery_status}` : ''}</span>
              </div>
              {d.reason && <div className="text-amber-300">{d.reason}</div>}
              <div className="text-white/80">{d.subject}</div>
              {d.status === 'PENDING_APPROVAL' ? (
                <>
                  <textarea rows={6} defaultValue={d.body} onChange={(e) => setEdits({ ...edits, [d.id]: e.target.value })} className="w-full px-3 py-2 rounded-lg bg-background-5 border border-stroke-1/15 text-white" />
                  <div className="flex gap-2">
                    <button onClick={() => act(d.id, () => approveDraft(d.id, edits[d.id] !== undefined ? { body: edits[d.id] } : undefined))} className="px-4 py-1.5 rounded-lg bg-opai-green/20 text-opai-green border border-opai-green/30 font-bold">Approve & send</button>
                    <button onClick={() => act(d.id, () => rejectDraft(d.id))} className="px-4 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 font-bold">Reject</button>
                  </div>
                </>
              ) : <pre className="whitespace-pre-wrap text-white/60">{d.body}</pre>}
            </div>
          ))}
        </div>
      </RevealAnimation>
    </div>
  );
}
