'use client';

import { useState, useEffect } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton, StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import StatCard from '@/src/components/app/stat-card/stat-card';
import {
  getExperiments,
  createExperiment,
  generateAiVariant,
  ExperimentItem,
} from '@/src/lib/api/experiments';
import { getCampaigns, Campaign } from '@/src/lib/api/campaigns';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import { PlusIcon, RefreshCwIcon, SparklesIcon } from '@/src/components/shared/icons/untitled-icons';

export default function ExperimentsPage() {
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');
  const [experiments, setExperiments] = useState<ExperimentItem[]>([]);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [expName, setExpName] = useState('');
  const [selectedCampaignId, setSelectedCampaignId] = useState('');
  const [varASubject, setVarASubject] = useState('');
  const [varABody, setVarABody] = useState('');
  const [varBSubject, setVarBSubject] = useState('');
  const [varBBody, setVarBBody] = useState('');
  const [generatingAi, setGeneratingAi] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) return;
      const [expData, campData] = await Promise.all([
        getExperiments(wsId).catch(() => []),
        getCampaigns(wsId).catch(() => []),
      ]);
      setExperiments(expData || []);
      setCampaigns(campData || []);
      if (campData && campData.length > 0 && !selectedCampaignId) {
        setSelectedCampaignId(campData[0].id);
      }
    } catch (err) {
      console.error('Error loading experiments:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expName || !varASubject || !varBSubject || !workspaceId) return;
    const targetCampId = selectedCampaignId || campaigns[0]?.id;
    if (!targetCampId) {
      toast.error('Campaign required', 'Create a campaign before launching an A/B experiment.');
      return;
    }

    try {
      setSubmitting(true);
      await createExperiment({
        workspace_id: workspaceId,
        campaign_id: targetCampId,
        name: expName.trim(),
        variant_a_subject: varASubject.trim(),
        variant_a_body: varABody.trim(),
        variant_b_subject: varBSubject.trim(),
        variant_b_body: varBBody.trim(),
      });
      setShowCreateModal(false);
      setExpName('');
      setVarASubject('');
      setVarABody('');
      setVarBSubject('');
      setVarBBody('');
      toast.success('Experiment launched');
      await loadData();
    } catch (err: unknown) {
      toast.error('Failed to launch experiment', err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleGenerateAiVariant = async () => {
    if (!varASubject) {
      toast.info('Variant A required', 'Enter Variant A subject first.');
      return;
    }
    try {
      setGeneratingAi(true);
      const res = await generateAiVariant(varASubject, varABody || '');
      setVarBSubject(res.subject_template || `Alternative: ${varASubject}`);
      setVarBBody(res.body_template || varABody);
      toast.success('Variant B generated');
    } catch (e: unknown) {
      toast.error('Generation failed', e instanceof Error ? e.message : 'AI service unavailable.');
    } finally {
      setGeneratingAi(false);
    }
  };

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 max-w-7xl">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              A/B Testing Experiments
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Run statistical email variation tests to optimize reply rates with 50/50 randomized lead splitting.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={loadData}
              className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-white/70 hover:text-white transition-all cursor-pointer"
            >
              <RefreshCwIcon className="size-4" />
            </button>
            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="px-5 py-2.5 rounded-xl bg-linear-to-r from-opai-purple to-opai-indigo text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 transition-opacity cursor-pointer shadow-lg shadow-opai-purple/20 flex items-center gap-2"
            >
              <PlusIcon className="size-4" />
              <span>Create A/B Experiment</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* KPI Cards */}
      <RevealAnimation delay={0.06} instant>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard title="Active Experiments" value={experiments.length.toString()} subtitle="Running Tests" accentColor="purple" icon="🧪" />
          <StatCard title="Statistical Engine" value="Z-Score Test" subtitle="Significance Scoring" accentColor="cyan" icon="📊" />
          <StatCard title="Lead Assignment" value="Deterministic" subtitle="50/50 Split Weight" accentColor="green" icon="🔒" />
          <StatCard title="AI Copy Generator" value="Groq Llama 3.3" subtitle="Variant Synthesis" accentColor="lemon" icon="🤖" />
        </div>
      </RevealAnimation>

      {/* Experiments List */}
      {loading ? (
        <div className="space-y-4">
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : experiments.length === 0 ? (
        <EmptyState
          icon="🧪"
          title="No A/B Experiments Yet"
          description="Create your first A/B experiment to automatically test multiple subject lines and email copy variants."
          action={{
            label: 'Create A/B Experiment',
            onClick: () => setShowCreateModal(true),
          }}
        />
      ) : (
        <RevealAnimation delay={0.1}>
          <div className="space-y-4">
            {experiments.map((exp) => (
              <div key={exp.id} className="bg-background-6 border border-stroke-1/10 rounded-2xl p-6 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="font-instrument-serif text-2xl text-white">{exp.name}</h3>
                    <p className="font-ibm-plex-mono text-tagline-4 text-white/50">
                      Variants: {exp.variants_count || 2} • Status: {exp.status}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-ibm-plex-mono text-xs bg-opai-green/20 text-opai-green px-2.5 py-1 rounded-lg border border-opai-green/30">
                      {exp.status}
                    </span>
                  </div>
                </div>

                {/* Statistical Confidence Footer */}
                <div className="p-3.5 rounded-xl bg-background-5 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-2 font-inter-tight text-tagline-3">
                  <div className="flex items-center gap-2">
                    <span className="size-2 rounded-full bg-opai-cyan shrink-0" />
                    <span className="text-white font-medium">{exp.confidence_label || 'Evaluating Data'}</span>
                  </div>
                  <span className="text-white/50 text-xs font-ibm-plex-mono">{exp.reasoning || 'Gathering reply signals...'}</span>
                </div>
              </div>
            ))}
          </div>
        </RevealAnimation>
      )}

      {/* Modal for Creating A/B Experiment */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-background-6 border border-stroke-1/10 rounded-2xl max-w-xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
              <h3 className="font-instrument-serif text-2xl text-white">Create New A/B Experiment</h3>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-xl cursor-pointer"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-4 font-inter-tight text-tagline-3">
              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Experiment Name</label>
                <input
                  type="text"
                  required
                  value={expName}
                  onChange={(e) => setExpName(e.target.value)}
                  placeholder="e.g. Subject Line Curiosity vs Direct Benefit"
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple font-inter-tight"
                />
              </div>

              {campaigns.length > 0 && (
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Select Campaign</label>
                  <select
                    value={selectedCampaignId}
                    onChange={(e) => setSelectedCampaignId(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple font-inter-tight cursor-pointer"
                  >
                    {campaigns.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.status})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="space-y-2">
                  <label className="block text-opai-purple font-ibm-plex-mono text-tagline-4 font-semibold">Variant A (Control)</label>
                  <input
                    type="text"
                    required
                    value={varASubject}
                    onChange={(e) => setVarASubject(e.target.value)}
                    placeholder="Subject line A..."
                    className="w-full px-3 py-2 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple text-xs"
                  />
                  <textarea
                    rows={4}
                    value={varABody}
                    onChange={(e) => setVarABody(e.target.value)}
                    placeholder="Email body copy A..."
                    className="w-full px-3 py-2 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple text-xs font-inter-tight"
                  />
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <label className="block text-opai-cyan font-ibm-plex-mono text-tagline-4 font-semibold">Variant B (Challenger)</label>
                    <button
                      type="button"
                      onClick={handleGenerateAiVariant}
                      disabled={generatingAi}
                      className="text-[10px] font-ibm-plex-mono text-opai-cyan hover:underline cursor-pointer disabled:opacity-50"
                    >
                      {generatingAi ? 'Generating...' : '✨ Auto-Generate AI'}
                    </button>
                  </div>
                  <input
                    type="text"
                    required
                    value={varBSubject}
                    onChange={(e) => setVarBSubject(e.target.value)}
                    placeholder="Subject line B..."
                    className="w-full px-3 py-2 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple text-xs"
                  />
                  <textarea
                    rows={4}
                    value={varBBody}
                    onChange={(e) => setVarBBody(e.target.value)}
                    placeholder="Email body copy B..."
                    className="w-full px-3 py-2 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple text-xs font-inter-tight"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-stroke-1/10">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-xl bg-background-5 text-white/70 hover:text-white cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="px-5 py-2 rounded-xl bg-linear-to-r from-opai-purple to-opai-indigo text-white font-ibm-plex-mono font-medium hover:opacity-90 disabled:opacity-50 cursor-pointer"
                >
                  {submitting ? 'Launching...' : 'Launch Experiment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
