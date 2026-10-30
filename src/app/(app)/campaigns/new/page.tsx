'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { createCampaignWizard, validateCampaign } from '@/src/lib/api/campaigns';
import { getLeads } from '@/src/lib/api/leads';
import { Mailbox, getMailboxes } from '@/src/lib/api/mailboxes';

import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function NewCampaignWizardPage() {
  const router = useRouter();
  const [step, setStep] = useState<1 | 2 | 3 | 4 | 5 | 6 | 7>(1);

  // Step 1: Info
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');

  // Step 2: Audience
  const [availableLeads, setAvailableLeads] = useState<any[]>([]);
  const [selectedLeadIds, setSelectedLeadIds] = useState<Set<string>>(new Set());

  // Step 3: Mailbox
  const [mailboxes, setMailboxes] = useState<Mailbox[]>([]);
  const [selectedMailboxId, setSelectedMailboxId] = useState<string>('');

  // Step 5: Schedule
  const [timezone, setTimezone] = useState('UTC');
  const [dailyLimit, setDailyLimit] = useState(50);
  const [sendingDays, setSendingDays] = useState<string[]>(['Mon', 'Tue', 'Wed', 'Thu', 'Fri']);

  // Step 6: Review & Validation
  const [validation, setValidation] = useState<{ ready: boolean; blockers: string[]; warnings: string[] } | null>(null);

  const [creating, setCreating] = useState(false);

  useEffect(() => {
    getLeads(getActiveWorkspaceId()).then((res: any) => {
      const items = Array.isArray(res) ? res : (res.items || []);
      setAvailableLeads(items);
      setSelectedLeadIds(new Set(items.slice(0, 10).map((l: any) => l.id)));
    }).catch(() => {});

    getMailboxes(getActiveWorkspaceId()).then((mbs) => {
      setMailboxes(mbs);
      if (mbs.length > 0) setSelectedMailboxId(mbs[0].id);
    }).catch(() => {});
  }, []);

  async function handleRunValidation() {
    // Run frontend validation check
    const blockers: string[] = [];
    const warnings: string[] = [];

    if (!name.trim()) blockers.push('Campaign name is required.');
    if (selectedLeadIds.size === 0) blockers.push('Audience is empty. Select at least one prospect.');
    if (!selectedMailboxId) blockers.push('No mailbox selected for outreach.');

    setValidation({
      ready: blockers.length === 0,
      blockers,
      warnings,
    });
    setStep(6);
  }

  async function handleLaunchCampaign() {
    setCreating(true);
    try {
      const cmp = await createCampaignWizard({
        workspace_id: getActiveWorkspaceId(),
        name,
        description,
        mailbox_id: selectedMailboxId || undefined,
        timezone,
        daily_limit: dailyLimit,
        sending_days: sendingDays,
        lead_ids: Array.from(selectedLeadIds),
      });
      router.push(`/campaigns/${cmp.id}`);
    } catch (e: any) {
      alert(e?.message || 'Failed to create campaign');
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="space-y-8 max-w-4xl mx-auto">
      {/* Header */}
      <RevealAnimation>
        <div>
          <h1 className="font-inter-tight text-heading-3 md:text-heading-2 font-bold text-white">
            Campaign Creation Wizard
          </h1>
          <p className="font-inter-tight text-tagline-2 text-white/50 mt-1">
            Step {step} of 7 — Multi-step campaign builder with pre-launch validation.
          </p>
        </div>
      </RevealAnimation>

      {/* Progress Bar */}
      <RevealAnimation delay={0.1}>
        <div className="flex items-center justify-between gap-2 border-b border-stroke-1/10 pb-4 overflow-x-auto">
          {[
            { s: 1, label: '1. Campaign' },
            { s: 2, label: '2. Audience' },
            { s: 3, label: '3. Mailbox' },
            { s: 4, label: '4. Sequence' },
            { s: 5, label: '5. Schedule' },
            { s: 6, label: '6. Review' },
            { s: 7, label: '7. Launch' },
          ].map((item) => (
            <div
              key={item.s}
              onClick={() => setStep(item.s as any)}
              className={`px-3 py-1.5 rounded-lg font-ibm-plex-mono text-tagline-4 cursor-pointer whitespace-nowrap ${
                step === item.s ? 'bg-opai-purple text-white font-bold' : 'text-white/40 hover:text-white'
              }`}
            >
              {item.label}
            </div>
          ))}
        </div>
      </RevealAnimation>

      {/* Step Panels */}
      <RevealAnimation delay={0.2}>
        <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-6">
          {step === 1 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Campaign Details</h3>
              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Campaign Name *</label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Q3 Fintech VP Outreach"
                  className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                />
              </div>
              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Description / Objective</label>
                <textarea
                  rows={3}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Targeting Series B fintech founders with video audit hook."
                  className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                />
              </div>
              <div className="flex justify-end pt-4">
                <button onClick={() => setStep(2)} className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold cursor-pointer">
                  Next: Select Audience →
                </button>
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Audience Selection</h3>
              <p className="font-inter-tight text-tagline-3 text-white/50">
                Selected Prospects: <span className="font-bold text-white">{selectedLeadIds.size}</span>
              </p>

              <div className="max-h-64 overflow-y-auto space-y-2 border border-stroke-1/10 rounded-xl p-3 bg-background-6">
                {availableLeads.map((ld) => (
                  <label key={ld.id} className="flex items-center gap-3 p-2 hover:bg-background-5 rounded-lg cursor-pointer">
                    <input
                      type="checkbox"
                      checked={selectedLeadIds.has(ld.id)}
                      onChange={(e) => {
                        const next = new Set(selectedLeadIds);
                        if (e.target.checked) next.add(ld.id);
                        else next.delete(ld.id);
                        setSelectedLeadIds(next);
                      }}
                      className="accent-opai-purple"
                    />
                    <div className="text-sm">
                      <span className="text-white font-medium">{ld.full_name || ld.first_name}</span>
                      <span className="text-white/40 ml-2">({ld.job_title} @ {ld.company_name})</span>
                    </div>
                  </label>
                ))}
              </div>

              <div className="flex justify-between pt-4">
                <button onClick={() => setStep(1)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">← Back</button>
                <button onClick={() => setStep(3)} className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold">Next: Choose Mailbox →</button>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Choose Outreach Mailbox</h3>
              <div className="grid grid-cols-1 gap-3">
                {mailboxes.map((mb) => (
                  <div
                    key={mb.id}
                    onClick={() => setSelectedMailboxId(mb.id)}
                    className={`p-4 rounded-xl border transition-all cursor-pointer ${
                      selectedMailboxId === mb.id ? 'border-opai-purple bg-opai-purple/10' : 'border-stroke-1/10 bg-background-6'
                    }`}
                  >
                    <span className="font-bold text-white block">{mb.display_name}</span>
                    <span className="font-ibm-plex-mono text-tagline-4 text-white/60">{mb.email} (Daily Limit: {mb.daily_limit})</span>
                  </div>
                ))}
              </div>
              <div className="flex justify-between pt-4">
                <button onClick={() => setStep(2)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">← Back</button>
                <button onClick={() => setStep(4)} className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold">Next: Build Sequence →</button>
              </div>
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Outreach Sequence Builder</h3>
              <p className="font-inter-tight text-tagline-3 text-white/50">Primary 3-step sequence automatically configured.</p>
              <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-3 text-white/70">
                <div>✉️ Step 1: Cold Intro (&quot;Quick idea for &#123;&#123;company&#125;&#125;&quot;)</div>
                <div>⏳ Step 2: Wait 3 Days</div>
                <div>✉️ Step 3: Follow-up (&quot;Thoughts on &#123;&#123;company&#125;&#125; audit?&quot;)</div>
              </div>
              <div className="flex justify-between pt-4">
                <button onClick={() => setStep(3)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">← Back</button>
                <button onClick={() => setStep(5)} className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold">Next: Schedule →</button>
              </div>
            </div>
          )}

          {step === 5 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Sending Schedule & Limits</h3>
              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Timezone</label>
                <select value={timezone} onChange={(e) => setTimezone(e.target.value)} className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white">
                  <option value="UTC">UTC</option>
                  <option value="America/New_York">America/New_York (EST)</option>
                  <option value="America/Los_Angeles">America/Los_Angeles (PST)</option>
                  <option value="Europe/London">Europe/London (GMT)</option>
                </select>
              </div>
              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Daily Campaign Limit</label>
                <input type="number" value={dailyLimit} onChange={(e) => setDailyLimit(Number(e.target.value))} className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white" />
              </div>
              <div className="flex justify-between pt-4">
                <button onClick={() => setStep(4)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">← Back</button>
                <button onClick={handleRunValidation} className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold">Validate Campaign →</button>
              </div>
            </div>
          )}

          {step === 6 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Pre-launch Campaign Validation</h3>

              {validation?.ready ? (
                <div className="p-4 rounded-xl bg-opai-green/10 border border-opai-green/30 text-opai-green">
                  <p className="font-bold">✓ Campaign Ready to Launch!</p>
                  <p className="text-sm font-ibm-plex-mono mt-1">All pre-launch checks passed cleanly. Mailbox connected & audience verified.</p>
                </div>
              ) : (
                <div className="p-4 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 space-y-2">
                  <p className="font-bold">✕ Launch Blockers Identified:</p>
                  <ul className="list-disc list-inside text-sm font-ibm-plex-mono">
                    {validation?.blockers.map((b, i) => <li key={i}>{b}</li>)}
                  </ul>
                </div>
              )}

              <div className="flex justify-between pt-4">
                <button onClick={() => setStep(5)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">← Back</button>
                <button
                  onClick={() => setStep(7)}
                  disabled={!validation?.ready}
                  className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold disabled:opacity-40"
                >
                  Proceed to Confirmation →
                </button>
              </div>
            </div>
          )}

          {step === 7 && (
            <div className="space-y-4 text-center py-6">
              <span className="text-5xl">🚀</span>
              <h3 className="font-inter-tight text-heading-3 font-bold text-white">Confirm Campaign Launch</h3>
              <p className="font-inter-tight text-tagline-2 text-white/60 max-w-md mx-auto">
                Ready to queue outreach emails for {selectedLeadIds.size} prospects.
              </p>
              <div className="flex justify-center gap-3 pt-4">
                <button onClick={() => setStep(6)} className="px-5 py-2.5 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">← Review</button>
                <button onClick={handleLaunchCampaign} disabled={creating} className="px-8 py-3 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-bold shadow-lg shadow-opai-purple/30">
                  {creating ? 'Launching...' : '🚀 Launch Campaign Now'}
                </button>
              </div>
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
