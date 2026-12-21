'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { createICP, deleteICP, generateICPDraft, getICPs, ICPProfile } from '@/src/lib/api/icps';

import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function ICPBuilderPage() {
  const [icps, setIcps] = useState<ICPProfile[]>([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [activeTab, setActiveTab] = useState<'ai' | 'manual'>('ai');

  // AI Mode Form
  const [promptDescription, setPromptDescription] = useState(
    'We build premium B2B SaaS software and Next.js applications for growing tech companies. I want to target founders, CEOs, and VP Sales at B2B SaaS companies with 10 to 100 employees in North America and Europe.'
  );

  // Draft for Human Review before saving
  const [draft, setDraft] = useState<{
    name: string;
    description: string;
    target_industries: string[];
    target_locations: string[];
    target_company_sizes: string[];
    target_job_titles: string[];
    target_departments: string[];
    target_seniority: string[];
    keywords: string[];
    exclusions: string[];
    pain_points: string[];
    value_propositions: string[];
  } | null>(null);

  // Manual Mode Form State
  const [manualName, setManualName] = useState('');
  const [manualDesc, setManualDesc] = useState('');
  const [manualTitles, setManualTitles] = useState('');
  const [manualIndustries, setManualIndustries] = useState('');
  const [manualSizes, setManualSizes] = useState('');

  useEffect(() => {
    loadICPs();
  }, []);

  async function loadICPs() {
    setLoading(true);
    try {
      const data = await getICPs(getActiveWorkspaceId());
      setIcps(data || []);
    } catch {
      setIcps([]);
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerateDraft() {
    if (!promptDescription.trim()) return;
    setGenerating(true);
    try {
      const res = await generateICPDraft(getActiveWorkspaceId(), promptDescription);
      setDraft(res);
    } catch (e) {
      alert(`AI ICP generation failed: ${e instanceof Error ? e.message : 'Check AI service status'}`);
    } finally {
      setGenerating(false);
    }
  }

  async function handleSaveDraft() {
    if (!draft) return;
    setLoading(true);
    try {
      await createICP({
        workspace_id: getActiveWorkspaceId(),
        name: draft.name,
        description: draft.description,
        target_industries: draft.target_industries,
        target_locations: draft.target_locations,
        target_company_sizes: draft.target_company_sizes,
        target_job_titles: draft.target_job_titles,
        target_departments: draft.target_departments,
        target_seniority: draft.target_seniority,
        keywords: draft.keywords,
        exclusions: draft.exclusions,
        pain_points: draft.pain_points,
        value_propositions: draft.value_propositions,
      });
      setDraft(null);
      await loadICPs();
    } catch (e) {
      alert(`Save failed: ${e instanceof Error ? e.message : 'Error'}`);
    } finally {
      setLoading(false);
    }
  }

  async function handleManualSave() {
    if (!manualName.trim()) return;
    setLoading(true);
    try {
      await createICP({
        workspace_id: getActiveWorkspaceId(),
        name: manualName,
        description: manualDesc,
        target_job_titles: manualTitles.split(',').map((s) => s.trim()).filter(Boolean),
        target_industries: manualIndustries.split(',').map((s) => s.trim()).filter(Boolean),
        target_company_sizes: manualSizes.split(',').map((s) => s.trim()).filter(Boolean),
      });
      setManualName('');
      setManualDesc('');
      setManualTitles('');
      setManualIndustries('');
      setManualSizes('');
      await loadICPs();
    } catch (e) {
      alert(`Manual save failed: ${e instanceof Error ? e.message : 'Error'}`);
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(id: string) {
    if (!confirm('Are you sure you want to delete this ICP?')) return;
    try {
      await deleteICP(id);
      await loadICPs();
    } catch (e) {
      alert(`Failed to delete ICP: ${e instanceof Error ? e.message : 'Error'}`);
    }
  }

  return (
    <div className="space-y-8 max-w-5xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple uppercase tracking-wider">
                🧠 AI Targeting Engine
              </span>
            </div>
            <h2 className="font-instrument-serif text-3xl md:text-4xl text-white font-normal">
              Ideal Customer Profiles (ICP)
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-1">
              Define who you want to reach and let AI turn your strategy into structured targeting criteria.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {/* Creation Mode Tabs */}
      <div className="flex border-b border-stroke-1/10 gap-6">
        <button
          type="button"
          onClick={() => setActiveTab('ai')}
          className={`pb-3 font-ibm-plex-mono text-tagline-3 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'ai'
              ? 'text-opai-purple border-b-2 border-opai-purple font-medium'
              : 'text-white/50 hover:text-white'
          }`}
        >
          <span>✨ AI Mode (Natural Language)</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab('manual')}
          className={`pb-3 font-ibm-plex-mono text-tagline-3 transition-colors cursor-pointer flex items-center gap-2 ${
            activeTab === 'manual'
              ? 'text-opai-purple border-b-2 border-opai-purple font-medium'
              : 'text-white/50 hover:text-white'
          }`}
        >
          <span>✏️ Manual Mode</span>
        </button>
      </div>

      {/* AI Mode Creation Card */}
      {activeTab === 'ai' && (
        <RevealAnimation delay={0.1} instant>
          <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 md:p-8 space-y-6">
            <div className="space-y-2">
              <label className="font-inter-tight text-tagline-2 font-medium text-white block">
                Describe Your Target Market & Product Offering
              </label>
              <p className="font-inter-tight text-tagline-4 text-white/50">
                Provide a plain English description of what you sell and who buys it. AI will generate a structured ICP.
              </p>
              <textarea
                rows={4}
                value={promptDescription}
                onChange={(e) => setPromptDescription(e.target.value)}
                className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-4 text-white font-inter-tight text-tagline-3 focus:outline-none focus:border-opai-purple transition-colors"
                placeholder="e.g., We sell automated compliance software for fintech startups with 20-200 employees..."
              />
            </div>

            <button
              type="button"
              disabled={generating}
              onClick={handleGenerateDraft}
              className="px-6 py-3 rounded-xl bg-linear-to-r from-opai-purple to-opai-cyan text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 transition-opacity cursor-pointer disabled:opacity-50 flex items-center gap-2"
            >
              {generating ? (
                <>
                  <span className="animate-spin">⏳</span> Analyzing with AI Engine...
                </>
              ) : (
                <>🧠 Generate ICP with AI</>
              )}
            </button>
          </div>
        </RevealAnimation>
      )}

      {/* Manual Mode Creation Card */}
      {activeTab === 'manual' && (
        <RevealAnimation delay={0.1} instant>
          <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 md:p-8 space-y-6">
            <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Create ICP Manually</h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="font-inter-tight text-tagline-3 text-white/80 block mb-1">ICP Profile Name</label>
                <input
                  type="text"
                  value={manualName}
                  onChange={(e) => setManualName(e.target.value)}
                  placeholder="e.g. Enterprise Fintech Buyers"
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl px-4 py-2.5 text-white font-inter-tight focus:outline-none focus:border-opai-purple"
                />
              </div>
              <div>
                <label className="font-inter-tight text-tagline-3 text-white/80 block mb-1">Description</label>
                <input
                  type="text"
                  value={manualDesc}
                  onChange={(e) => setManualDesc(e.target.value)}
                  placeholder="e.g. Targeting VP Risk and Chief Compliance Officers"
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl px-4 py-2.5 text-white font-inter-tight focus:outline-none focus:border-opai-purple"
                />
              </div>
              <div>
                <label className="font-inter-tight text-tagline-3 text-white/80 block mb-1">Target Job Titles (comma separated)</label>
                <input
                  type="text"
                  value={manualTitles}
                  onChange={(e) => setManualTitles(e.target.value)}
                  placeholder="Founder, CEO, VP Sales, CRO"
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl px-4 py-2.5 text-white font-inter-tight focus:outline-none focus:border-opai-purple"
                />
              </div>
              <div>
                <label className="font-inter-tight text-tagline-3 text-white/80 block mb-1">Target Industries (comma separated)</label>
                <input
                  type="text"
                  value={manualIndustries}
                  onChange={(e) => setManualIndustries(e.target.value)}
                  placeholder="B2B SaaS, Software, Fintech"
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl px-4 py-2.5 text-white font-inter-tight focus:outline-none focus:border-opai-purple"
                />
              </div>
            </div>
            <button
              type="button"
              onClick={handleManualSave}
              className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-medium hover:opacity-90 transition-opacity cursor-pointer"
            >
              Save Manual ICP
            </button>
          </div>
        </RevealAnimation>
      )}

      {/* Human Review / Edit Section for Generated Draft */}
      {draft && (
        <RevealAnimation delay={0.15} instant>
          <div className="rounded-2xl border border-opai-purple/50 bg-background-5 p-6 md:p-8 space-y-6">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-4">
              <div>
                <span className="font-ibm-plex-mono text-tagline-4 text-opai-cyan uppercase block mb-0.5">
                  ⚡ Human Review & Edit Mode
                </span>
                <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                  Generated Draft: {draft.name}
                </h3>
              </div>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setDraft(null)}
                  className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono text-tagline-4 hover:text-white"
                >
                  Discard
                </button>
                <button
                  type="button"
                  onClick={handleSaveDraft}
                  className="px-5 py-2.5 rounded-xl bg-opai-green text-black font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90"
                >
                  ✓ Approve & Save ICP
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <label className="font-ibm-plex-mono text-tagline-4 text-white/60 block">Target Job Titles</label>
                <input
                  type="text"
                  value={draft.target_job_titles.join(', ')}
                  onChange={(e) =>
                    setDraft({ ...draft, target_job_titles: e.target.value.split(',').map((s) => s.trim()) })
                  }
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight text-tagline-3"
                />
              </div>

              <div className="space-y-2">
                <label className="font-ibm-plex-mono text-tagline-4 text-white/60 block">Target Industries</label>
                <input
                  type="text"
                  value={draft.target_industries.join(', ')}
                  onChange={(e) =>
                    setDraft({ ...draft, target_industries: e.target.value.split(',').map((s) => s.trim()) })
                  }
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight text-tagline-3"
                />
              </div>

              <div className="space-y-2">
                <label className="font-ibm-plex-mono text-tagline-4 text-white/60 block">Target Company Sizes</label>
                <input
                  type="text"
                  value={draft.target_company_sizes.join(', ')}
                  onChange={(e) =>
                    setDraft({ ...draft, target_company_sizes: e.target.value.split(',').map((s) => s.trim()) })
                  }
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight text-tagline-3"
                />
              </div>

              <div className="space-y-2">
                <label className="font-ibm-plex-mono text-tagline-4 text-white/60 block">Target Locations</label>
                <input
                  type="text"
                  value={draft.target_locations.join(', ')}
                  onChange={(e) =>
                    setDraft({ ...draft, target_locations: e.target.value.split(',').map((s) => s.trim()) })
                  }
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight text-tagline-3"
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="font-ibm-plex-mono text-tagline-4 text-white/60 block">Key Customer Pain Points</label>
              <textarea
                rows={2}
                value={draft.pain_points.join('\n')}
                onChange={(e) => setDraft({ ...draft, pain_points: e.target.value.split('\n') })}
                className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight text-tagline-3"
              />
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* Active ICP Profiles List */}
      <RevealAnimation delay={0.2} instant>
        <div className="space-y-4">
          <h3 className="font-instrument-serif text-2xl text-white font-normal">Active ICP Profiles ({icps.length})</h3>

          {loading ? (
            <div className="p-8 text-center text-white/50 font-ibm-plex-mono">Loading ICP Profiles...</div>
          ) : icps.length === 0 ? (
            <div className="p-8 rounded-2xl border border-stroke-1/10 bg-background-5 text-center text-white/50">
              No ICP profiles found. Generate one with AI above!
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4">
              {icps.map((icp) => (
                <div key={icp.id} className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 space-y-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h4 className="font-inter-tight text-tagline-1 font-semibold text-white">{icp.name}</h4>
                      <p className="font-inter-tight text-tagline-4 text-white/60 mt-0.5">{icp.description}</p>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-3 py-1 rounded-lg">
                        {icp.status}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleDelete(icp.id)}
                        className="text-white/40 hover:text-red-400 p-1 font-ibm-plex-mono text-tagline-4"
                      >
                        ✕ Delete
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 font-inter-tight text-tagline-4">
                    <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-white/40 block mb-1">Job Titles</span>
                      <span className="text-white font-medium">
                        {icp.target_job_titles?.length ? icp.target_job_titles.join(', ') : 'Any'}
                      </span>
                    </div>

                    <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-white/40 block mb-1">Industries</span>
                      <span className="text-white font-medium">
                        {icp.target_industries?.length ? icp.target_industries.join(', ') : 'Any'}
                      </span>
                    </div>

                    <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-white/40 block mb-1">Company Sizes</span>
                      <span className="text-white font-medium">
                        {icp.target_company_sizes?.length ? icp.target_company_sizes.join(', ') : 'Any'}
                      </span>
                    </div>

                    <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-white/40 block mb-1">Locations</span>
                      <span className="text-white font-medium">
                        {icp.target_locations?.length ? icp.target_locations.join(', ') : 'Any'}
                      </span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
