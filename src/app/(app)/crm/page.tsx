'use client';

import { useEffect, useMemo, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import {
  createDeal,
  Deal as ApiDeal,
  deleteDeal,
  getDeals,
  getPipelineStages,
  moveDealStage,
  PipelineStage as ApiStage,
  seedPipelineStages,
} from '@/src/lib/api/deals';
import { getLeads, Lead as ApiLead } from '@/src/lib/api/leads';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useTheme } from '@/src/context/ThemeContext';
import { useToast } from '@/src/context/ToastContext';
import {
  BriefcaseIcon,
  LayersIcon,
  PlusIcon,
  RefreshCwIcon,
  SearchIcon,
  SparklesIcon,
  TrashIcon,
  XIcon,
} from '@/src/components/shared/icons/untitled-icons';

type ViewMode = 'kanban' | 'list';

const STAGE_ACCENTS = [
  'bg-sky-500',
  'bg-indigo-500',
  'bg-violet-500',
  'bg-amber-500',
  'bg-emerald-500',
  'bg-rose-500',
];

export default function CRMPage() {
  const { theme } = useTheme();
  const toast = useToast();
  const isLight = theme === 'light';

  const [deals, setDeals] = useState<ApiDeal[]>([]);
  const [stages, setStages] = useState<ApiStage[]>([]);
  const [leads, setLeads] = useState<ApiLead[]>([]);
  const [workspaceId, setWorkspaceId] = useState('');
  const [loading, setLoading] = useState(true);

  const [viewMode, setViewMode] = useState<ViewMode>('kanban');
  const [searchQuery, setSearchQuery] = useState('');
  const [draggedDealId, setDraggedDealId] = useState<string | null>(null);
  const [dragOverStageId, setDragOverStageId] = useState<string | null>(null);

  // Create Deal Modal
  const [showModal, setShowModal] = useState(false);
  const [dealTitle, setDealTitle] = useState('');
  const [dealValue, setDealValue] = useState('10000');
  const [dealNotes, setDealNotes] = useState('');
  const [selectedStage, setSelectedStage] = useState('');
  const [selectedLead, setSelectedLead] = useState('');
  const [creating, setCreating] = useState(false);
  const [seeding, setSeeding] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) {
        setDeals([]);
        setStages([]);
        setLeads([]);
        return;
      }
      const [dealsData, stagesData, leadsData] = await Promise.all([
        getDeals(wsId).catch(() => []),
        getPipelineStages(wsId).catch(() => []),
        getLeads(wsId).catch(() => ({ items: [] })),
      ]);
      setDeals(dealsData || []);
      setStages(stagesData || []);
      const leadItems = leadsData?.items || [];
      setLeads(leadItems);
      if (stagesData && stagesData.length > 0 && !selectedStage) {
        setSelectedStage(stagesData[0].id);
      }
      if (leadItems.length > 0 && !selectedLead) {
        setSelectedLead(leadItems[0].id);
      }
    } catch (err) {
      console.error('Error loading CRM pipeline:', err);
      toast.error('Failed to load pipeline', 'Could not fetch CRM deals or stages.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && showModal) setShowModal(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [showModal]);

  const filteredDeals = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return deals;
    return deals.filter(
      (d) =>
        d.title.toLowerCase().includes(q) ||
        (d.lead_name || '').toLowerCase().includes(q) ||
        (d.lead_company || '').toLowerCase().includes(q) ||
        (d.stage_name || '').toLowerCase().includes(q)
    );
  }, [deals, searchQuery]);

  const totalDeals = deals.length;
  const pipelineValue = deals.reduce((sum, d) => sum + (d.value || 0), 0);
  const avgDealSize = totalDeals > 0 ? Math.round(pipelineValue / totalDeals) : 0;
  const closedWonValue = deals
    .filter((d) => (d.stage_name || '').toLowerCase().includes('won'))
    .reduce((sum, d) => sum + (d.value || 0), 0);

  const handleSeedStages = async () => {
    if (!workspaceId) return;
    try {
      setSeeding(true);
      const seeded = await seedPipelineStages(workspaceId);
      setStages(seeded);
      if (seeded.length > 0) setSelectedStage(seeded[0].id);
      toast.success('Pipeline stages initialized', '6 default sales stages are ready.');
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Could not seed stages';
      toast.error('Stage setup failed', msg);
    } finally {
      setSeeding(false);
    }
  };

  const handleMoveStage = async (dealId: string, targetStageId: string) => {
    const deal = deals.find((d) => d.id === dealId);
    const targetStage = stages.find((s) => s.id === targetStageId);
    if (!deal || !targetStage || deal.stage_id === targetStageId) return;

    const previousDeals = deals;
    // Optimistic update
    setDeals((prev) =>
      prev.map((d) =>
        d.id === dealId ? { ...d, stage_id: targetStageId, stage_name: targetStage.name } : d
      )
    );

    try {
      await moveDealStage(dealId, targetStageId, workspaceId);
      toast.success('Deal moved', `${deal.title} → ${targetStage.name}`);
    } catch (err: unknown) {
      setDeals(previousDeals);
      const msg = err instanceof Error ? err.message : 'Failed to move deal';
      toast.error('Stage update failed', msg);
    }
  };

  const handleDeleteDeal = async (deal: ApiDeal) => {
    const previousDeals = deals;
    setDeals((prev) => prev.filter((d) => d.id !== deal.id));
    try {
      await deleteDeal(deal.id, workspaceId);
      toast.info('Opportunity removed', deal.title);
    } catch (err: unknown) {
      setDeals(previousDeals);
      const msg = err instanceof Error ? err.message : 'Could not delete deal';
      toast.error('Delete failed', msg);
    }
  };

  const handleCreateDeal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!dealTitle.trim() || !workspaceId || !selectedLead) {
      toast.error('Missing required fields', 'Select a workspace, lead, and enter a title.');
      return;
    }

    try {
      setCreating(true);
      await createDeal({
        workspace_id: workspaceId,
        lead_id: selectedLead,
        stage_id: selectedStage || (stages[0]?.id ?? ''),
        title: dealTitle.trim(),
        value: parseFloat(dealValue) || 10000,
        notes: dealNotes.trim() || undefined,
      });
      setShowModal(false);
      setDealTitle('');
      setDealValue('10000');
      setDealNotes('');
      toast.success('Opportunity created', dealTitle.trim());
      await loadData();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : String(err);
      toast.error('Failed to create deal', msg);
    } finally {
      setCreating(false);
    }
  };

  const cardBg = isLight
    ? 'bg-white border-slate-200 shadow-xs'
    : 'bg-background-5 border-white/10';
  const mutedText = isLight ? 'text-slate-500' : 'text-white/60';
  const subtleText = isLight ? 'text-slate-400' : 'text-white/40';

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
          <div>
            <h1 className={`font-instrument-serif text-3.5xl font-normal ${isLight ? 'text-slate-900' : 'text-white'}`}>
              Sales Pipeline & Deals
            </h1>
            <p className={`font-inter-tight text-tagline-3 mt-0.5 ${mutedText}`}>
              Drag opportunities across stages, monitor deal velocity, and track closed-won revenue.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div
              className={`flex items-center gap-2 px-3 py-2 rounded-xl border ${
                isLight ? 'bg-white border-slate-200' : 'bg-background-5 border-white/10'
              }`}
            >
              <SearchIcon className={`size-4 ${subtleText}`} />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter deals or leads…"
                className={`bg-transparent font-inter-tight text-tagline-3 w-40 sm:w-52 focus:outline-none ${
                  isLight ? 'text-slate-900 placeholder:text-slate-400' : 'text-white placeholder:text-white/40'
                }`}
              />
            </div>

            <div
              className={`inline-flex rounded-xl border p-1 ${
                isLight ? 'bg-slate-100 border-slate-200' : 'bg-background-5 border-white/10'
              }`}
            >
              <button
                type="button"
                onClick={() => setViewMode('kanban')}
                className={`px-3 py-1.5 rounded-lg font-inter-tight text-tagline-4 font-medium transition-all cursor-pointer ${
                  viewMode === 'kanban'
                    ? isLight
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'bg-white/15 text-white'
                    : mutedText
                }`}
              >
                Kanban
              </button>
              <button
                type="button"
                onClick={() => setViewMode('list')}
                className={`px-3 py-1.5 rounded-lg font-inter-tight text-tagline-4 font-medium transition-all cursor-pointer ${
                  viewMode === 'list'
                    ? isLight
                      ? 'bg-white text-slate-900 shadow-xs'
                      : 'bg-white/15 text-white'
                    : mutedText
                }`}
              >
                List
              </button>
            </div>

            <button
              type="button"
              onClick={loadData}
              title="Refresh pipeline"
              className={`p-2.5 rounded-xl border transition-all cursor-pointer ${
                isLight
                  ? 'bg-white border-slate-200 text-slate-600 hover:text-slate-900'
                  : 'bg-white/5 border-white/10 text-white/70 hover:text-white'
              }`}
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
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.05} instant>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className={`p-5 rounded-2xl border space-y-1 ${cardBg}`}>
              <span className={`font-inter-tight text-tagline-4 ${mutedText}`}>Open Opportunities</span>
              <div className={`font-instrument-serif text-3xl font-normal ${isLight ? 'text-slate-900' : 'text-white'}`}>
                {totalDeals}
              </div>
              <span className={`font-ibm-plex-mono text-[10px] block ${subtleText}`}>
                Across {stages.length} pipeline stages
              </span>
            </div>

            <div className={`p-5 rounded-2xl border space-y-1 ${cardBg}`}>
              <span className={`font-inter-tight text-tagline-4 ${mutedText}`}>Total Pipeline Value</span>
              <div className="font-instrument-serif text-3xl text-emerald-500 font-normal">
                ${pipelineValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-opai-cyan block">
                Active opportunity volume
              </span>
            </div>

            <div className={`p-5 rounded-2xl border space-y-1 ${cardBg}`}>
              <span className={`font-inter-tight text-tagline-4 ${mutedText}`}>Average Deal Size</span>
              <div className={`font-instrument-serif text-3xl font-normal ${isLight ? 'text-slate-900' : 'text-white'}`}>
                ${avgDealSize.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className={`font-ibm-plex-mono text-[10px] block ${subtleText}`}>
                Mean contract value
              </span>
            </div>

            <div className={`p-5 rounded-2xl border space-y-1 ${cardBg}`}>
              <span className={`font-inter-tight text-tagline-4 ${mutedText}`}>Closed Won</span>
              <div className="font-instrument-serif text-3xl text-indigo-400 font-normal">
                ${closedWonValue.toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className={`font-ibm-plex-mono text-[10px] block ${subtleText}`}>
                Converted revenue
              </span>
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* Pipeline Board / List */}
      <RevealAnimation delay={0.08} instant>
        {!loading && stages.length === 0 ? (
          <div className={`p-8 rounded-2xl border text-center space-y-4 ${cardBg}`}>
            <LayersIcon className={`size-8 mx-auto ${mutedText}`} />
            <div className="space-y-1">
              <h2 className={`font-instrument-serif text-2xl ${isLight ? 'text-slate-900' : 'text-white'}`}>
                Initialize Your Sales Pipeline
              </h2>
              <p className={`font-inter-tight text-tagline-3 max-w-md mx-auto ${mutedText}`}>
                Seed the 6 standard B2B sales stages (Lead, Qualified, Proposal, Negotiation, Closed Won, Closed Lost) to start tracking deals.
              </p>
            </div>
            <button
              type="button"
              disabled={seeding}
              onClick={handleSeedStages}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all cursor-pointer disabled:opacity-50"
            >
              <SparklesIcon className="size-4" />
              <span>{seeding ? 'Initializing…' : 'Seed Default Stages'}</span>
            </button>
          </div>
        ) : !loading && deals.length === 0 && viewMode === 'list' ? (
          <EmptyState
            icon={<BriefcaseIcon className="size-6" />}
            title="No Deals in Pipeline"
            description="Deals are created automatically when prospects reply positively or when you add opportunities manually."
            actionText="Create First Opportunity"
            onAction={() => setShowModal(true)}
          />
        ) : viewMode === 'kanban' ? (
          <div className="flex gap-4 overflow-x-auto pb-4 snap-x">
            {stages.map((stage, stageIdx) => {
              const stageDeals = filteredDeals.filter((d) => d.stage_id === stage.id);
              const stageTotal = stageDeals.reduce((sum, d) => sum + (d.value || 0), 0);
              const isDropTarget = dragOverStageId === stage.id;
              const accentClass = STAGE_ACCENTS[stageIdx % STAGE_ACCENTS.length];

              return (
                <div
                  key={stage.id}
                  onDragOver={(e) => {
                    e.preventDefault();
                    if (dragOverStageId !== stage.id) setDragOverStageId(stage.id);
                  }}
                  onDragLeave={() => setDragOverStageId(null)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setDragOverStageId(null);
                    if (draggedDealId) {
                      handleMoveStage(draggedDealId, stage.id);
                      setDraggedDealId(null);
                    }
                  }}
                  className={`flex flex-col min-w-[290px] w-[310px] shrink-0 rounded-2xl border p-3.5 transition-all snap-start ${
                    isDropTarget
                      ? 'border-opai-green ring-2 ring-opai-green/30'
                      : isLight
                      ? 'bg-slate-100/80 border-slate-200'
                      : 'bg-white/[0.02] border-white/10'
                  }`}
                >
                  {/* Column Header */}
                  <div className="flex items-center justify-between gap-2 pb-3 mb-3 border-b border-white/10">
                    <div className="flex items-center gap-2 min-w-0">
                      <span className={`size-2.5 rounded-full shrink-0 ${accentClass}`} />
                      <h3
                        className={`font-inter-tight text-tagline-3 font-semibold truncate ${
                          isLight ? 'text-slate-900' : 'text-white'
                        }`}
                      >
                        {stage.name}
                      </h3>
                      <span
                        className={`font-ibm-plex-mono text-[10px] px-1.5 py-0.5 rounded-md ${
                          isLight ? 'bg-white text-slate-600' : 'bg-white/10 text-white/70'
                        }`}
                      >
                        {stageDeals.length}
                      </span>
                    </div>
                    <span className="font-ibm-plex-mono text-[11px] font-semibold text-emerald-500 shrink-0">
                      ${stageTotal.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                    </span>
                  </div>

                  {/* Cards */}
                  <div className="space-y-3 flex-1 min-h-[140px]">
                    {stageDeals.length === 0 ? (
                      <div
                        className={`h-28 rounded-xl border border-dashed flex items-center justify-center font-inter-tight text-tagline-4 ${
                          isLight ? 'border-slate-300 text-slate-400' : 'border-white/10 text-white/30'
                        }`}
                      >
                        Drop deal here
                      </div>
                    ) : (
                      stageDeals.map((deal) => (
                        <div
                          key={deal.id}
                          draggable
                          onDragStart={() => setDraggedDealId(deal.id)}
                          onDragEnd={() => {
                            setDraggedDealId(null);
                            setDragOverStageId(null);
                          }}
                          className={`group p-4 rounded-xl border cursor-grab active:cursor-grabbing transition-all space-y-2.5 ${
                            draggedDealId === deal.id ? 'opacity-50 scale-[0.98]' : ''
                          } ${
                            isLight
                              ? 'bg-white border-slate-200 hover:border-indigo-300 shadow-xs'
                              : 'bg-background-5 border-white/10 hover:border-opai-purple/40'
                          }`}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <h4
                              className={`font-inter-tight text-tagline-3 font-semibold leading-snug line-clamp-2 ${
                                isLight ? 'text-slate-900' : 'text-white'
                              }`}
                            >
                              {deal.title}
                            </h4>
                            <button
                              type="button"
                              onClick={() => handleDeleteDeal(deal)}
                              title="Delete opportunity"
                              className={`opacity-0 group-hover:opacity-100 p-1 rounded-lg transition-all cursor-pointer ${
                                isLight
                                  ? 'text-slate-400 hover:text-rose-600 hover:bg-rose-50'
                                  : 'text-white/40 hover:text-rose-400 hover:bg-rose-500/10'
                              }`}
                            >
                              <TrashIcon className="size-3.5" />
                            </button>
                          </div>

                          <div className="flex items-center justify-between gap-2">
                            <span className="font-instrument-serif text-xl text-emerald-500 font-normal">
                              ${(deal.value || 0).toLocaleString()}
                            </span>
                            {deal.lead_company && (
                              <span
                                className={`font-ibm-plex-mono text-[10px] px-2 py-0.5 rounded truncate max-w-[140px] ${
                                  isLight ? 'bg-slate-100 text-slate-600' : 'bg-white/5 text-white/60'
                                }`}
                              >
                                {deal.lead_company}
                              </span>
                            )}
                          </div>

                          {(deal.lead_name || deal.lead_email) && (
                            <p className={`font-inter-tight text-tagline-4 truncate ${mutedText}`}>
                              {deal.lead_name || deal.lead_email}
                            </p>
                          )}

                          <select
                            aria-label={`Move ${deal.title} stage`}
                            value={deal.stage_id}
                            onChange={(e) => handleMoveStage(deal.id, e.target.value)}
                            className={`w-full px-2.5 py-1.5 rounded-lg border font-ibm-plex-mono text-[11px] focus:outline-none cursor-pointer ${
                              isLight
                                ? 'bg-slate-50 border-slate-200 text-slate-700'
                                : 'bg-white/5 border-white/10 text-white/80'
                            }`}
                          >
                            {stages.map((s) => (
                              <option key={s.id} value={s.id}>
                                Stage: {s.name}
                              </option>
                            ))}
                          </select>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className={`rounded-2xl border overflow-hidden ${cardBg}`}>
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr
                    className={`border-b font-ibm-plex-mono text-[11px] uppercase ${
                      isLight ? 'border-slate-200 bg-slate-50 text-slate-500' : 'border-white/10 bg-white/[0.02] text-white/50'
                    }`}
                  >
                    <th className="py-3 px-4">Opportunity</th>
                    <th className="py-3 px-4">Contact</th>
                    <th className="py-3 px-4">Stage</th>
                    <th className="py-3 px-4 text-right">Value</th>
                    <th className="py-3 px-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {filteredDeals.map((deal) => (
                    <tr key={deal.id} className={isLight ? 'hover:bg-slate-50' : 'hover:bg-white/[0.02]'}>
                      <td className={`py-3.5 px-4 font-inter-tight text-tagline-3 font-medium ${isLight ? 'text-slate-900' : 'text-white'}`}>
                        {deal.title}
                      </td>
                      <td className={`py-3.5 px-4 font-inter-tight text-tagline-4 ${mutedText}`}>
                        {deal.lead_name || deal.lead_email || '—'}
                      </td>
                      <td className="py-3.5 px-4">
                        <select
                          value={deal.stage_id}
                          onChange={(e) => handleMoveStage(deal.id, e.target.value)}
                          className={`px-2.5 py-1 rounded-lg border font-ibm-plex-mono text-[11px] ${
                            isLight
                              ? 'bg-white border-slate-200 text-slate-700'
                              : 'bg-background-5 border-white/10 text-white/80'
                          }`}
                        >
                          {stages.map((s) => (
                            <option key={s.id} value={s.id}>
                              {s.name}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="py-3.5 px-4 text-right font-instrument-serif text-lg text-emerald-500">
                        ${(deal.value || 0).toLocaleString()}
                      </td>
                      <td className="py-3.5 px-4 text-right">
                        <button
                          type="button"
                          onClick={() => handleDeleteDeal(deal)}
                          className="p-1.5 rounded-lg text-rose-400 hover:bg-rose-500/10 transition-colors cursor-pointer"
                        >
                          <TrashIcon className="size-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </RevealAnimation>

      {/* Create Deal Modal */}
      {showModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
          onClick={() => setShowModal(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="New Sales Opportunity"
            onClick={(e) => e.stopPropagation()}
            className={`w-full max-w-md rounded-2xl border p-6 space-y-5 shadow-2xl ${
              isLight ? 'bg-white border-slate-200 text-slate-900' : 'bg-[#0b0e14] border-white/10 text-white'
            }`}
          >
            <div className="flex items-center justify-between">
              <h2 className="font-instrument-serif text-2xl font-normal">New Sales Opportunity</h2>
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className={`p-1.5 rounded-lg cursor-pointer ${isLight ? 'hover:bg-slate-100 text-slate-500' : 'hover:bg-white/10 text-white/50'}`}
              >
                <XIcon className="size-4" />
              </button>
            </div>

            <form onSubmit={handleCreateDeal} className="space-y-4 font-inter-tight text-tagline-3">
              <div className="space-y-1.5">
                <label className={`font-medium ${isLight ? 'text-slate-700' : 'text-white/80'}`}>Opportunity Title *</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. CloudScale Annual Enterprise Contract"
                  value={dealTitle}
                  onChange={(e) => setDealTitle(e.target.value)}
                  className={`w-full px-4 py-2.5 rounded-xl border focus:outline-none focus:border-opai-purple ${
                    isLight
                      ? 'bg-slate-50 border-slate-200 text-slate-900 placeholder:text-slate-400'
                      : 'bg-white/[0.03] border-white/10 text-white placeholder-white/40'
                  }`}
                />
              </div>

              <div className="space-y-1.5">
                <label className={`font-medium ${isLight ? 'text-slate-700' : 'text-white/80'}`}>Contract Value ($ USD)</label>
                <input
                  type="number"
                  min="0"
                  value={dealValue}
                  onChange={(e) => setDealValue(e.target.value)}
                  className={`w-full px-4 py-2.5 rounded-xl border focus:outline-none focus:border-opai-purple ${
                    isLight
                      ? 'bg-slate-50 border-slate-200 text-slate-900'
                      : 'bg-white/[0.03] border-white/10 text-white'
                  }`}
                />
              </div>

              {leads.length > 0 ? (
                <div className="space-y-1.5">
                  <label className={`font-medium ${isLight ? 'text-slate-700' : 'text-white/80'}`}>Lead / Contact *</label>
                  <select
                    value={selectedLead}
                    onChange={(e) => setSelectedLead(e.target.value)}
                    className={`w-full px-4 py-2.5 rounded-xl border focus:outline-none focus:border-opai-purple ${
                      isLight
                        ? 'bg-slate-50 border-slate-200 text-slate-900'
                        : 'bg-background-5 border-white/10 text-white'
                    }`}
                  >
                    {leads.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.full_name || l.email || l.id}
                      </option>
                    ))}
                  </select>
                </div>
              ) : (
                <p className="text-tagline-4 text-amber-500">
                  Add or import at least one lead before creating a deal.
                </p>
              )}

              {stages.length > 0 && (
                <div className="space-y-1.5">
                  <label className={`font-medium ${isLight ? 'text-slate-700' : 'text-white/80'}`}>Pipeline Stage</label>
                  <select
                    value={selectedStage}
                    onChange={(e) => setSelectedStage(e.target.value)}
                    className={`w-full px-4 py-2.5 rounded-xl border focus:outline-none focus:border-opai-purple ${
                      isLight
                        ? 'bg-slate-50 border-slate-200 text-slate-900'
                        : 'bg-background-5 border-white/10 text-white'
                    }`}
                  >
                    {stages.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.name}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="space-y-1.5">
                <label className={`font-medium ${isLight ? 'text-slate-700' : 'text-white/80'}`}>Notes</label>
                <textarea
                  rows={2}
                  placeholder="Next steps, key stakeholders, or timeline…"
                  value={dealNotes}
                  onChange={(e) => setDealNotes(e.target.value)}
                  className={`w-full px-4 py-2 rounded-xl border focus:outline-none focus:border-opai-purple ${
                    isLight
                      ? 'bg-slate-50 border-slate-200 text-slate-900 placeholder:text-slate-400'
                      : 'bg-white/[0.03] border-white/10 text-white placeholder-white/40'
                  }`}
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className={`px-4 py-2 rounded-xl font-medium cursor-pointer ${mutedText}`}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !dealTitle.trim() || !selectedLead}
                  className="px-5 py-2.5 rounded-xl bg-opai-green text-black font-semibold hover:bg-opai-green/90 transition-all disabled:opacity-50 cursor-pointer"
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
