'use client';

import { useState, useEffect } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { getDashboardSummary, DashboardSummary } from '@/src/lib/api/dashboard';
import { getCampaigns, Campaign } from '@/src/lib/api/campaigns';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import {
  SendIcon,
  MailIcon,
  MessageSquareIcon,
  CalendarIcon,
  ZapIcon,
  CheckCircleIcon,
} from '@/src/components/shared/icons/untitled-icons';

export default function AnalyticsPage() {
  const [timeRange, setTimeRange] = useState<'7d' | '30d' | '90d'>('7d');
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function load() {
      try {
        setLoading(true);
        const wsId = await resolveActiveWorkspaceId();
        const days = timeRange === '7d' ? 7 : timeRange === '30d' ? 30 : 90;
        const [sum, camps] = await Promise.all([
          getDashboardSummary(wsId || undefined, days).catch(() => null),
          wsId ? getCampaigns(wsId).catch(() => []) : Promise.resolve([]),
        ]);
        setSummary(sum);
        setCampaigns(camps || []);
      } catch (e) {
        console.error('Error loading analytics:', e);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [timeRange]);

  const totalSent = summary?.total_emails_sent || 0;
  const deliverability = summary?.deliverability_rate || 100.0;
  const replyRate = summary?.reply_rate || 0.0;
  const meetings = summary?.meetings_requested || 0;
  const volume = summary?.weekly_volume || [];
  const sentiment = summary?.reply_sentiment || { positive: 0, neutral: 0, negative: 0 };

  const maxSent = Math.max(...volume.map((v) => v.sent), 5);

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="font-instrument-serif text-3xl sm:text-4xl text-white font-normal">
              Outreach Analytics & Performance
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Production deliverability, real reply rates, and campaign sequence conversions
            </p>
          </div>

          <div className="flex items-center gap-1 bg-background-5 border border-stroke-1/10 p-1 rounded-xl">
            {(['7d', '30d', '90d'] as const).map((range) => (
              <button
                key={range}
                type="button"
                onClick={() => setTimeRange(range)}
                className={`px-3 py-1.5 rounded-lg font-ibm-plex-mono text-[11px] transition-all cursor-pointer ${
                  timeRange === range
                    ? 'bg-opai-purple text-white font-medium shadow-md shadow-opai-purple/20'
                    : 'text-white/50 hover:text-white'
                }`}
              >
                {range === '7d' ? 'Last 7 Days' : range === '30d' ? 'Last 30 Days' : 'Last 90 Days'}
              </button>
            ))}
          </div>
        </div>
      </RevealAnimation>

      {/* Summary Stat Cards */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.06} instant>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-2">
              <span className="font-inter-tight text-tagline-3 text-white/60">Total Outbound Sent</span>
              <div className="font-instrument-serif text-3.5xl font-normal text-white">{totalSent}</div>
              <span className="font-ibm-plex-mono text-[11px] text-opai-cyan block">
                {deliverability}% deliverability
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-2">
              <span className="font-inter-tight text-tagline-3 text-white/60">Reply Rate</span>
              <div className="font-instrument-serif text-3.5xl font-normal text-white">{replyRate}%</div>
              <span className="font-ibm-plex-mono text-[11px] text-opai-green block">
                {summary?.total_replies || 0} replies received
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-2">
              <span className="font-inter-tight text-tagline-3 text-white/60">Meetings Requested</span>
              <div className="font-instrument-serif text-3.5xl font-normal text-white">{meetings}</div>
              <span className="font-ibm-plex-mono text-[11px] text-opai-lemon block">
                Direct calendar requests
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-2">
              <span className="font-inter-tight text-tagline-3 text-white/60">Active Pipeline</span>
              <div className="font-instrument-serif text-3.5xl font-normal text-white">
                ${(summary?.pipeline_value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className="font-ibm-plex-mono text-[11px] text-emerald-400 block">
                {summary?.open_opportunities || 0} open deals
              </span>
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* Charts Section */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column (2/3): Volume Chart */}
        <RevealAnimation delay={0.1} instant className="lg:col-span-2">
          <div className="rounded-3xl border border-stroke-1/10 bg-background-5 p-7 h-full flex flex-col justify-between space-y-6">
            <div>
              <h3 className="font-instrument-serif text-2xl font-normal text-white">
                Delivery & Response Volume
              </h3>
              <p className="font-inter-tight text-tagline-3 text-white/50 mt-0.5">
                Daily timeline of dispatched campaign emails and inbound responses.
              </p>
            </div>

            {volume.length === 0 || totalSent === 0 ? (
              <EmptyState
                title="No Delivery Data Yet"
                description="When your campaigns dispatch emails, real volume bars and delivery trends will appear here."
              />
            ) : (
              <div className="w-full">
                <div className="h-44 flex items-end justify-between gap-3 pt-6">
                  {volume.map((d, i) => {
                    const sentH = Math.max((d.sent / maxSent) * 120, 8);
                    const repH = Math.max((d.replied / maxSent) * 120, d.replied > 0 ? 8 : 0);

                    return (
                      <div key={i} className="flex-1 flex flex-col items-center gap-2">
                        <div className="w-full flex items-end justify-center gap-1 h-32">
                          <div
                            style={{ height: `${sentH}px` }}
                            className="w-full max-w-[28px] rounded-t-md bg-opai-purple/50 hover:bg-opai-purple transition-all"
                            title={`Sent: ${d.sent}`}
                          />
                          {d.replied > 0 && (
                            <div
                              style={{ height: `${repH}px` }}
                              className="w-full max-w-[28px] rounded-t-md bg-opai-green hover:bg-opai-green/80 transition-all"
                              title={`Replied: ${d.replied}`}
                            />
                          )}
                        </div>
                        <span className="font-ibm-plex-mono text-[11px] text-white/40">{d.day}</span>
                      </div>
                    );
                  })}
                </div>

                <div className="flex items-center gap-6 pt-4 border-t border-stroke-1/10 text-tagline-4 font-ibm-plex-mono">
                  <div className="flex items-center gap-1.5 text-white/60">
                    <span className="size-2 rounded-full bg-opai-purple" />
                    <span>Emails Sent</span>
                  </div>
                  <div className="flex items-center gap-1.5 text-white/60">
                    <span className="size-2 rounded-full bg-opai-green" />
                    <span>Inbound Replies</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        </RevealAnimation>

        {/* Right Column (1/3): AI Reply Sentiment Breakdown */}
        <RevealAnimation delay={0.12} instant>
          <div className="rounded-3xl border border-stroke-1/10 bg-background-5 p-7 h-full space-y-6">
            <div>
              <h3 className="font-instrument-serif text-2xl font-normal text-white">
                Reply Sentiment
              </h3>
              <p className="font-inter-tight text-tagline-3 text-white/50 mt-0.5">
                AI semantic intent breakdown from real inbound responses.
              </p>
            </div>

            <div className="space-y-4">
              <div className="space-y-1.5">
                <div className="flex justify-between font-inter-tight text-tagline-3 text-white/80">
                  <span>Positive & Interested</span>
                  <span className="font-ibm-plex-mono text-opai-green">{sentiment.positive || 0}%</span>
                </div>
                <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                  <div
                    style={{ width: `${sentiment.positive || 0}%` }}
                    className="h-full bg-opai-green rounded-full transition-all duration-500"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex justify-between font-inter-tight text-tagline-3 text-white/80">
                  <span>Neutral & Questions</span>
                  <span className="font-ibm-plex-mono text-opai-cyan">{sentiment.neutral || 0}%</span>
                </div>
                <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                  <div
                    style={{ width: `${sentiment.neutral || 0}%` }}
                    className="h-full bg-opai-cyan rounded-full transition-all duration-500"
                  />
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="flex justify-between font-inter-tight text-tagline-3 text-white/80">
                  <span>Negative & Objections</span>
                  <span className="font-ibm-plex-mono text-rose-400">{sentiment.negative || 0}%</span>
                </div>
                <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                  <div
                    style={{ width: `${sentiment.negative || 0}%` }}
                    className="h-full bg-rose-500 rounded-full transition-all duration-500"
                  />
                </div>
              </div>
            </div>
          </div>
        </RevealAnimation>
      </div>

      {/* Campaign Performance Table */}
      <RevealAnimation delay={0.14} instant>
        <div className="rounded-3xl border border-stroke-1/10 bg-background-5 p-7 space-y-5">
          <h3 className="font-instrument-serif text-2xl font-normal text-white">
            Campaign Performance Breakdown
          </h3>

          {campaigns.length === 0 ? (
            <EmptyState
              title="No Campaigns Created Yet"
              description="Create and launch an outreach sequence to view deliverability, open rates, and conversion tracking per campaign."
              actionText="Create Campaign"
              actionHref="/campaigns"
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left font-inter-tight text-tagline-3">
                <thead>
                  <tr className="border-b border-stroke-1/10 text-white/40 font-ibm-plex-mono text-[11px] uppercase">
                    <th className="pb-3 font-medium">Campaign Name</th>
                    <th className="pb-3 font-medium">Status</th>
                    <th className="pb-3 font-medium text-right">Recipients</th>
                    <th className="pb-3 font-medium text-right">Sent</th>
                    <th className="pb-3 font-medium text-right">Replies</th>
                    <th className="pb-3 font-medium text-right">Interested</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {campaigns.map((c) => (
                    <tr key={c.id} className="hover:bg-white/[0.02] transition-colors">
                      <td className="py-3.5 font-semibold text-white">{c.name}</td>
                      <td className="py-3.5">
                        <span className="font-ibm-plex-mono text-[10px] px-2 py-0.5 rounded bg-white/10 text-white">
                          {c.status}
                        </span>
                      </td>
                      <td className="py-3.5 text-right font-ibm-plex-mono text-white/70">{c.recipients_count || 0}</td>
                      <td className="py-3.5 text-right font-ibm-plex-mono text-white/70">{c.sent_count || 0}</td>
                      <td className="py-3.5 text-right font-ibm-plex-mono text-opai-green">{c.replies_count || 0}</td>
                      <td className="py-3.5 text-right font-ibm-plex-mono text-opai-cyan">{c.interested_count || 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
