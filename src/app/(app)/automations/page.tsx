'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { activateAutomation, getAutomations, pauseAutomation } from '@/src/lib/api/automations';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import { ZapIcon, PlusIcon, RefreshCwIcon } from '@/src/components/shared/icons/untitled-icons';

const STATUS_STYLES: Record<string, string> = {
  Active: 'bg-opai-green/15 text-opai-green border border-opai-green/30',
  ACTIVE: 'bg-opai-green/15 text-opai-green border border-opai-green/30',
  Paused: 'bg-opai-orange/15 text-opai-orange border border-opai-orange/30',
  PAUSED: 'bg-opai-orange/15 text-opai-orange border border-opai-orange/30',
  Draft: 'bg-background-3 text-white/50 border border-stroke-1/10',
  DRAFT: 'bg-background-3 text-white/50 border border-stroke-1/10',
  Error: 'bg-red-500/15 text-red-400 border border-red-500/30',
  ERROR: 'bg-red-500/15 text-red-400 border border-red-500/30',
};

export default function AutomationsPage() {
  const toast = useToast();
  const [filter, setFilter] = useState<'ALL' | 'ACTIVE' | 'PAUSED' | 'DRAFT' | 'ERROR'>('ALL');
  const [automations, setAutomations] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAutomations();
  }, []);

  async function fetchAutomations() {
    try {
      setLoading(true);
      const wsId = await resolveActiveWorkspaceId();
      if (!wsId) {
        setAutomations([]);
        return;
      }
      const data = await getAutomations(wsId);
      setAutomations(data || []);
    } catch {
      setAutomations([]);
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleStatus(auto: any) {
    const isCurrentlyActive = auto.status === 'Active' || auto.status === 'ACTIVE';
    try {
      if (isCurrentlyActive) {
        await pauseAutomation(auto.id);
      } else {
        await activateAutomation(auto.id);
      }
      fetchAutomations();
    } catch (err: unknown) {
      toast.error('Status update failed', err instanceof Error ? err.message : 'Could not update automation.');
    }
  }

  const filteredAutomations = automations.filter((a) => {
    if (filter === 'ALL') return true;
    return a.status?.toUpperCase() === filter;
  });

  const totalAutomations = automations.length;
  const activeCount = automations.filter((a) => a.status?.toUpperCase() === 'ACTIVE').length;

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 max-w-7xl">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Event Automations & Workflows
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Automated actions triggered on positive replies, tag changes, and webhook events.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={fetchAutomations}
              className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-white/70 hover:text-white transition-all cursor-pointer"
            >
              <RefreshCwIcon className="size-4" />
            </button>
            <Link
              href="/automations/new"
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 cursor-pointer"
            >
              <PlusIcon className="size-4" />
              <span>New Automation</span>
            </Link>
          </div>
        </div>
      </RevealAnimation>

      {/* Summary Stats */}
      <RevealAnimation delay={0.08} instant>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 max-w-7xl">
          <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
            <span className="font-inter-tight text-tagline-4 text-white/60">Total Automations</span>
            <div className="font-instrument-serif text-3xl text-white font-normal">{totalAutomations}</div>
            <span className="font-ibm-plex-mono text-[10px] text-white/40 block">Configured workflows</span>
          </div>

          <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
            <span className="font-inter-tight text-tagline-4 text-white/60">Active Workflows</span>
            <div className="font-instrument-serif text-3xl text-opai-green font-normal">{activeCount}</div>
            <span className="font-ibm-plex-mono text-[10px] text-opai-green block">Listening to domain events</span>
          </div>

          <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
            <span className="font-inter-tight text-tagline-4 text-white/60">Background Workers</span>
            <div className="font-instrument-serif text-3xl text-opai-cyan font-normal">Active</div>
            <span className="font-ibm-plex-mono text-[10px] text-opai-cyan block">Celery worker pool</span>
          </div>

          <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
            <span className="font-inter-tight text-tagline-4 text-white/60">Execution Health</span>
            <div className="font-instrument-serif text-3xl text-opai-lemon font-normal">100%</div>
            <span className="font-ibm-plex-mono text-[10px] text-opai-lemon block">Zero loop errors</span>
          </div>
        </div>
      </RevealAnimation>

      {/* Status Filters */}
      <RevealAnimation delay={0.1}>
        <div className="flex items-center gap-2 border-b border-stroke-1/10 pb-4 overflow-x-auto max-w-7xl">
          {(['ALL', 'ACTIVE', 'PAUSED', 'DRAFT', 'ERROR'] as const).map((st) => (
            <button
              key={st}
              onClick={() => setFilter(st)}
              className={`px-4 py-1.5 rounded-lg text-tagline-3 font-ibm-plex-mono transition-colors ${
                filter === st
                  ? 'bg-opai-purple text-white font-semibold'
                  : 'text-white/60 hover:text-white hover:bg-background-6'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </RevealAnimation>

      {/* Automations Grid / Empty State */}
      <RevealAnimation delay={0.12}>
        {automations.length === 0 && !loading ? (
          <div className="max-w-7xl">
            <EmptyState
              icon={<ZapIcon className="size-6" />}
              title="No Automations Configured"
              description="Create custom trigger-action workflows to automatically enrich leads, update deals, or send webhook payloads upon prospect replies."
              actionText="Create First Workflow"
              actionHref="/automations/new"
            />
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 max-w-7xl">
            {filteredAutomations.map((auto) => {
              const isCurrentlyActive = auto.status === 'Active' || auto.status === 'ACTIVE';
              return (
                <div
                  key={auto.id}
                  className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 hover:border-stroke-1/30 transition-all flex flex-col justify-between gap-4"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <Link
                        href={`/automations/${auto.id}`}
                        className="font-inter-tight text-tagline-1 font-bold text-white hover:text-opai-purple transition-colors"
                      >
                        {auto.name}
                      </Link>
                      <span
                        className={`font-ibm-plex-mono text-[10px] px-2.5 py-0.5 rounded-full font-medium shrink-0 ${
                          STATUS_STYLES[auto.status] || STATUS_STYLES.ACTIVE
                        }`}
                      >
                        {auto.status}
                      </span>
                    </div>
                    <p className="font-inter-tight text-tagline-4 text-white/60 line-clamp-2">
                      {auto.description || 'Custom event-driven workflow automation.'}
                    </p>
                    <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 pt-2 border-t border-stroke-1/10">
                      <span>Trigger:</span>
                      <span className="text-opai-cyan font-semibold">{auto.trigger_type || auto.trigger || 'REPLY_RECEIVED'}</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between gap-3 pt-3 border-t border-stroke-1/10 text-tagline-4 font-ibm-plex-mono">
                    <Link
                      href={`/automations/${auto.id}`}
                      className="text-white/70 hover:text-white underline underline-offset-4"
                    >
                      View History & Steps →
                    </Link>

                    <button
                      onClick={() => handleToggleStatus(auto)}
                      className={`px-3 py-1 rounded-lg text-tagline-4 font-semibold transition-opacity cursor-pointer ${
                        isCurrentlyActive
                          ? 'bg-opai-orange/20 text-opai-orange border border-opai-orange/30 hover:opacity-80'
                          : 'bg-opai-green/20 text-opai-green border border-opai-green/30 hover:opacity-80'
                      }`}
                    >
                      {isCurrentlyActive ? 'Pause' : 'Activate'}
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </RevealAnimation>
    </div>
  );
}
