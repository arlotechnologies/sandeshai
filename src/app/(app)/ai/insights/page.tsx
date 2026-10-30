'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton, StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { AIInsights, getAIInsights } from '@/src/lib/api/ai';
import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { SparklesIcon, RefreshCwIcon } from '@/src/components/shared/icons/untitled-icons';

export default function AIInsightsPage() {
  const [insights, setInsights] = useState<AIInsights | null>(null);
  const [loading, setLoading] = useState(true);
  const workspaceId = getActiveWorkspaceId();

  async function loadInsights() {
    try {
      setLoading(true);
      const data = await getAIInsights(workspaceId);
      setInsights(data);
    } catch {
      setInsights(null);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadInsights();
  }, [workspaceId]);

  const dist = insights?.fit_distribution;
  const hasData = (dist?.total_analyzed || 0) > 0;

  return (
    <div className="space-y-8 max-w-5xl mx-auto pb-12">
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className="font-ibm-plex-mono text-tagline-4 text-opai-cyan uppercase tracking-wider">
                📊 Analytics & Intelligence
              </span>
            </div>
            <h1 className="font-instrument-serif text-3xl md:text-4xl text-white font-normal">
              AI Prospect Insights & Lead Fit
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-1">
              Real-time qualification distribution and high-intent prospect spotlight derived from live workspace intelligence.
            </p>
          </div>

          <button
            type="button"
            onClick={loadInsights}
            className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-white/70 hover:text-white transition-all cursor-pointer self-start sm:self-auto"
          >
            <RefreshCwIcon className="size-4" />
          </button>
        </div>
      </RevealAnimation>

      {/* Summary KPI Row */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.06} instant>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-5 space-y-1">
              <span className="font-ibm-plex-mono text-tagline-4 text-white/40 uppercase">Total Analyzed</span>
              <span className="font-instrument-serif text-3xl text-white block">
                {dist?.total_analyzed || 0}
              </span>
              <span className="font-inter-tight text-tagline-4 text-opai-cyan block">Prospects scored</span>
            </div>

            <div className="rounded-2xl border border-opai-green/30 bg-background-5 p-5 space-y-1">
              <span className="font-ibm-plex-mono text-tagline-4 text-opai-green uppercase">Excellent Fit (85-100)</span>
              <span className="font-instrument-serif text-3xl text-white block">
                {dist?.excellent_fit || 0}
              </span>
              <span className="font-inter-tight text-tagline-4 text-opai-green/80 block">Ready for outreach</span>
            </div>

            <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-5 space-y-1">
              <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple uppercase">Good Fit (70-84)</span>
              <span className="font-instrument-serif text-3xl text-white block">
                {dist?.good_fit || 0}
              </span>
              <span className="font-inter-tight text-tagline-4 text-opai-purple/80 block">High qualification</span>
            </div>

            <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-5 space-y-1">
              <span className="font-ibm-plex-mono text-tagline-4 text-white/40 uppercase">Active ICP Profiles</span>
              <span className="font-instrument-serif text-3xl text-white block">
                {insights?.active_icp_count || 0}
              </span>
              <span className="font-inter-tight text-tagline-4 text-white/50 block">Targeting personas</span>
            </div>
          </div>
        </RevealAnimation>
      )}

      {!loading && !hasData ? (
        <EmptyState
          icon="🧠"
          title="No Prospect Intelligence Scored Yet"
          description="Import leads and run AI qualification analysis to visualize your buyer fit distribution and high-intent prospects."
          action={{ label: 'View Prospect Directory', href: '/leads' }}
        />
      ) : (
        <>
          {/* Fit Score Distribution Progress Bars */}
          <RevealAnimation delay={0.1} instant>
            <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 space-y-6">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Lead Fit Score Distribution</h3>
              <div className="space-y-4">
                {[
                  { label: 'Excellent Fit (85-100)', count: dist?.excellent_fit || 0, color: 'bg-opai-green', text: 'text-opai-green' },
                  { label: 'Good Fit (70-84)', count: dist?.good_fit || 0, color: 'bg-opai-purple', text: 'text-opai-purple' },
                  { label: 'Medium Fit (40-69)', count: dist?.medium_fit || 0, color: 'bg-opai-cyan', text: 'text-opai-cyan' },
                  { label: 'Low Fit (0-39)', count: dist?.low_fit || 0, color: 'bg-red-400', text: 'text-red-400' },
                ].map((item) => {
                  const pct = dist?.total_analyzed ? Math.round((item.count / dist.total_analyzed) * 100) : 0;
                  return (
                    <div key={item.label} className="space-y-1.5 font-inter-tight text-tagline-3">
                      <div className="flex justify-between">
                        <span className="text-white/80">{item.label}</span>
                        <span className={`font-ibm-plex-mono font-medium ${item.text}`}>
                          {item.count} ({pct}%)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-background-6 overflow-hidden">
                        <div className={`h-full ${item.color} rounded-full`} style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </RevealAnimation>

          {/* Top High-Intent Prospects */}
          {insights?.top_prospects && insights.top_prospects.length > 0 && (
            <RevealAnimation delay={0.15} instant>
              <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 space-y-4">
                <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Top High-Intent Prospects</h3>
                <div className="space-y-3">
                  {insights.top_prospects.map((p) => (
                    <div key={p.id} className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex items-center justify-between gap-4">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-inter-tight text-white font-semibold">{p.name}</span>
                          <span className="font-ibm-plex-mono text-tagline-4 text-white/40">• {p.job_title || 'Prospect'} at {p.company_name || 'Account'}</span>
                        </div>
                        {p.recommended_angle && (
                          <p className="font-inter-tight text-tagline-4 text-white/60 mt-1">{p.recommended_angle}</p>
                        )}
                      </div>
                      <span className="font-ibm-plex-mono text-tagline-3 bg-opai-green/15 text-opai-green border border-opai-green/30 px-3 py-1.5 rounded-xl font-bold shrink-0">
                        {p.final_score} / 100
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </RevealAnimation>
          )}
        </>
      )}
    </div>
  );
}
