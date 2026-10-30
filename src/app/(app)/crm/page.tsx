'use client';

import { useState, useEffect } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { getDeals, getPipelineStages, createDeal, Deal as ApiDeal, PipelineStage as ApiStage } from '@/src/lib/api/deals';
import { BriefcaseIcon, PlusIcon, RefreshCwIcon } from '@/src/components/shared/icons/untitled-icons';

export default function CRMPage() {
  const [deals, setDeals] = useState<ApiDeal[]>([]);
  const [stages, setStages] = useState<ApiStage[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [dealTitle, setDealTitle] = useState('');
  const [dealValue, setDealValue] = useState('10000');
  const [selectedStage, setSelectedStage] = useState('');
  const [creating, setCreating] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const [dealsData, stagesData] = await Promise.all([
        getDeals('').catch(() => []),
        getPipelineStages('').catch(() => []),
      ]);
      setDeals(dealsData || []);
      setStages(stagesData || []);
      if (stagesData && stagesData.length > 0 && !selectedStage) {
        setSelectedStage(stagesData[0].id);
      }
    } catch (err) {
      console.error('Error loading CRM pipeline:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const totalDeals = deals.length;
  const pipelineValue = deals.reduce((sum, d) => sum + (d.value || 0), 0);
  const avgDealSize = totalDeals > 0 ? Math.round(pipelineValue / totalDeals) : 0;

  const handleCreateDeal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dealTitle.trim()) return;

    try {
      setCreating(true);
      await createDeal({
        workspace_id: '',
        lead_id: '00000000-0000-0000-0000-000000000000',
        stage_id: selectedStage || (stages[0]?.id ?? ''),
        title: dealTitle.trim(),
        value: parseFloat(dealValue) || 10000,
      });
      setShowModal(false);
      setDealTitle('');
      setDealValue('10000');
      await loadData();
    } catch (err: any) {
      alert(`Failed to create deal: ${err?.message || err}`);
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 max-w-7xl">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Sales Pipeline & Deals
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Track deal velocity, opportunity values, and revenue conversions from outreach campaigns.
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
              onClick={() => setShowModal(true)}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 cursor-pointer"
            >
              <PlusIcon className="size-4" />
              <span>New Opportunity</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* KPI Stats */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-7xl">
          {Array.from({ length: 3 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.06} instant>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 max-w-7xl">
            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Open Opportunities</span>
              <div className="font-instrument-serif text-3xl text-white font-normal">{totalDeals}</div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block">
                Active pipeline records
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Total Pipeline Value</span>
              <div className="font-instrument-serif text-3xl text-opai-green font-normal">
                ${pipelineValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-opai-cyan block">
                Weighted contract value
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Average Deal Size</span>
              <div className="font-instrument-serif text-3xl text-white font-normal">
                ${avgDealSize.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block">
                Per closed opportunity
              </span>
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* Kanban / Deals List */}
      <RevealAnimation delay={0.1} instant>
        {deals.length === 0 && !loading ? (
          <div className="max-w-7xl">
            <EmptyState
              icon={<BriefcaseIcon className="size-6" />}
              title="No Deals in Pipeline"
              description="Deals are automatically created when prospects positively reply to outreach campaigns or when you add opportunities manually."
              actionText="Create First Opportunity"
              onAction={() => setShowModal(true)}
            />
          </div>
        ) : (
          <div className="max-w-7xl space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {deals.map((deal) => (
                <div
                  key={deal.id}
                  className="p-5 rounded-2xl border border-white/5 bg-background-5 hover:border-opai-purple/30 transition-all space-y-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-ibm-plex-mono text-[10px] uppercase px-2 py-0.5 rounded bg-white/5 text-white/70">
                      {deal.stage_name || 'Prospect'}
                    </span>
                    <span className="font-instrument-serif text-xl text-opai-green font-normal">
                      ${(deal.value || 0).toLocaleString()}
                    </span>
                  </div>

                  <h3 className="font-inter-tight text-tagline-2 font-semibold text-white truncate">
                    {deal.title}
                  </h3>

                  <div className="text-tagline-4 font-inter-tight text-white/60 space-y-0.5">
                    {deal.lead_name && <div>Contact: {deal.lead_name}</div>}
                    {deal.lead_company && <div>Company: {deal.lead_company}</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </RevealAnimation>

      {/* Create Deal Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-lg rounded-3xl border border-stroke-1/20 bg-background-5 p-7 space-y-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="font-instrument-serif text-2xl text-white font-normal">
                New Opportunity
              </h3>
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-sm"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateDeal} className="space-y-4 font-inter-tight text-tagline-3">
              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Deal / Opportunity Title</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. CloudScale Annual Enterprise Contract"
                  value={dealTitle}
                  onChange={(e) => setDealTitle(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white placeholder-white/40 focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Contract Value ($ USD)</label>
                <input
                  type="number"
                  min="0"
                  value={dealValue}
                  onChange={(e) => setDealValue(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                />
              </div>

              {stages.length > 0 && (
                <div className="space-y-1.5">
                  <label className="text-white/80 font-medium">Pipeline Stage</label>
                  <select
                    value={selectedStage}
                    onChange={(e) => setSelectedStage(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-xl bg-background-5 border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                  >
                    {stages.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-xl text-white/60 hover:text-white font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !dealTitle.trim()}
                  className="px-5 py-2.5 rounded-xl bg-opai-green text-black font-semibold hover:bg-opai-green/90 transition-all disabled:opacity-50"
                >
                  {creating ? 'Saving...' : 'Save Opportunity'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
