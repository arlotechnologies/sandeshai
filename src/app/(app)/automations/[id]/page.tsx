'use client';

import { useEffect, useState, use } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { activateAutomation, deleteAutomation, getAutomation, getAutomationRuns, pauseAutomation } from '@/src/lib/api/automations';
import { useToast } from '@/src/context/ToastContext';

export default function AutomationDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const automationId = resolvedParams.id;
  const router = useRouter();
  const toast = useToast();

  const [automation, setAutomation] = useState<any>(null);
  const [runs, setRuns] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchDetail();
  }, [automationId]);

  async function fetchDetail() {
    try {
      setLoading(true);
      const data = await getAutomation(automationId);
      setAutomation(data);
      const runData = await getAutomationRuns(automationId);
      setRuns(runData || []);
    } catch {
      setAutomation(null);
      setRuns([]);
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleStatus() {
    if (!automation) return;
    const isCurrentlyActive = automation.status === 'ACTIVE' || automation.status === 'Active';
    try {
      if (isCurrentlyActive) {
        await pauseAutomation(automation.id);
      } else {
        await activateAutomation(automation.id);
      }
      fetchDetail();
    } catch (err: unknown) {
      toast.error('Status update failed', err instanceof Error ? err.message : 'Could not update automation.');
    }
  }

  async function handleDelete() {
    if (!confirm('Are you sure you want to delete this automation?')) return;
    try {
      await deleteAutomation(automationId);
      toast.info('Automation deleted');
      router.push('/automations');
    } catch (err: unknown) {
      toast.error('Delete failed', err instanceof Error ? err.message : 'Could not delete automation.');
    }
  }

  if (loading) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <div className="h-6 w-32 bg-white/10 rounded-lg animate-pulse" />
        <CardSkeleton />
        <CardSkeleton />
      </div>
    );
  }

  if (!automation) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <Link
          href="/automations"
          className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
        >
          ← Back to Automations
        </Link>
        <EmptyState
          icon="⚡"
          title="Automation Not Found"
          description="The requested automation workflow could not be found in your active workspace."
          action={{ label: 'Return to Automations', href: '/automations' }}
        />
      </div>
    );
  }

  const isCurrentlyActive = automation.status === 'ACTIVE' || automation.status === 'Active';

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div className="space-y-1">
            <div className="flex items-center gap-3">
              <Link
                href="/automations"
                className="font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
              >
                ← Back
              </Link>
              <h1 className="font-instrument-serif text-3xl text-white font-normal">{automation.name}</h1>
              <span
                className={`font-ibm-plex-mono text-tagline-4 px-2.5 py-0.5 rounded-full border ${
                  isCurrentlyActive
                    ? 'bg-opai-green/20 text-opai-green border-opai-green/30'
                    : 'bg-white/10 text-white/60 border-white/20'
                }`}
              >
                {automation.status}
              </span>
            </div>
            <p className="font-inter-tight text-tagline-3 text-white/60">{automation.description}</p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleToggleStatus}
              className={`px-4 py-2 rounded-xl font-ibm-plex-mono text-tagline-3 font-semibold transition-all cursor-pointer ${
                isCurrentlyActive
                  ? 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30 hover:bg-yellow-500/30'
                  : 'bg-opai-green text-black hover:bg-opai-green/90'
              }`}
            >
              {isCurrentlyActive ? '⏸ Pause' : '▶ Activate'}
            </button>
            <button
              onClick={handleDelete}
              className="px-4 py-2 rounded-xl bg-red-500/10 text-red-400 border border-red-500/20 font-ibm-plex-mono text-tagline-3 hover:bg-red-500/20 transition-all cursor-pointer"
            >
              Delete
            </button>
          </div>
        </div>
      </RevealAnimation>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Steps List */}
        <div className="md:col-span-2 space-y-4">
          <RevealAnimation delay={0.1} instant>
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
              <h2 className="font-instrument-serif text-2xl text-white font-normal">Workflow Steps</h2>

              {/* Trigger */}
              <div className="p-4 rounded-xl bg-background-6 border border-opai-purple/30 space-y-1">
                <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple block">TRIGGER</span>
                <span className="font-inter-tight text-tagline-2 text-white font-semibold">{automation.trigger_type}</span>
              </div>

              {/* Actions */}
              <div className="space-y-3 pt-2">
                {automation.steps?.map((step: any, idx: number) => (
                  <div key={step.id || idx} className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex items-center justify-between">
                    <div className="space-y-0.5">
                      <span className="font-ibm-plex-mono text-tagline-4 text-white/40 block">STEP {step.position || idx + 1}</span>
                      <span className="font-inter-tight text-tagline-3 text-white font-medium">{step.type}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </RevealAnimation>
        </div>

        {/* Run History Sidebar */}
        <div className="space-y-4">
          <RevealAnimation delay={0.15} instant>
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
              <h3 className="font-instrument-serif text-2xl text-white font-normal">Execution History</h3>

              {runs.length === 0 ? (
                <p className="font-inter-tight text-tagline-4 text-white/40 text-center py-6">
                  No executions recorded yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {runs.map((r: any) => (
                    <div key={r.id} className="p-3 rounded-xl bg-background-6 border border-stroke-1/5 text-tagline-4 space-y-1">
                      <div className="flex justify-between items-center font-ibm-plex-mono">
                        <span className={r.status === 'COMPLETED' ? 'text-opai-green' : 'text-yellow-400'}>
                          {r.status}
                        </span>
                        <span className="text-white/40">{new Date(r.created_at).toLocaleTimeString()}</span>
                      </div>
                      <span className="text-white/50 block font-ibm-plex-mono text-[10px]">Event: {r.event_id || 'Trigger'}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </RevealAnimation>
        </div>
      </div>
    </div>
  );
}
