'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { useTheme } from '@/src/context/ThemeContext';
import {
  getDashboardSummary,
  DashboardSummary,
} from '@/src/lib/api/dashboard';
import {
  getPriorityMessages,
  SyncedMessage,
} from '@/src/lib/api/inbox';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import {
  TargetIcon,
  SendIcon,
  MailIcon,
  MessageSquareIcon,
  CalendarIcon,
  SparklesIcon,
  ZapIcon,
  ArrowRightIcon,
  BotIcon,
  BriefcaseIcon,
  BuildingIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  PlusIcon,
  RefreshCwIcon,
} from '@/src/components/shared/icons/untitled-icons';

function getGreeting() {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}

function Sparkline({ data, color, height = 28 }: { data: number[]; color: string; height?: number }) {
  const w = 80;
  const h = height;
  const safeData = data.length > 1 ? data : [0, data[0] || 0];
  const max = Math.max(...safeData, 1);
  const pts = safeData
    .map((v, i) => `${(i / (safeData.length - 1)) * w},${h - (v / max) * h}`)
    .join(' ');

  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} fill="none" className="overflow-visible">
      <polyline points={pts} stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" fill="none" />
      <circle
        cx={w}
        cy={h - (safeData[safeData.length - 1] / max) * h}
        r="2.5"
        fill={color}
      />
    </svg>
  );
}

function ActivityBarChart({ volume, isLight }: { volume: Array<{ day: string; sent: number; replied: number }>; isLight: boolean }) {
  if (!volume || volume.length === 0) {
    return (
      <div className="h-40 flex items-center justify-center text-center">
        <p className="font-inter-tight text-tagline-3 text-white/40">No email delivery volume recorded yet.</p>
      </div>
    );
  }

  const maxSent = Math.max(...volume.map((d) => d.sent), 5);
  const chartH = 100;
  const barW = 28;
  const gap = 14;
  const totalW = volume.length * (barW + gap) - gap;

  return (
    <div className="w-full overflow-x-auto">
      <svg
        viewBox={`0 0 ${totalW} ${chartH + 32}`}
        width="100%"
        height={chartH + 32}
        preserveAspectRatio="none"
        className="min-w-[280px]"
      >
        {volume.map((d, i) => {
          const x = i * (barW + gap);
          const sentH = Math.max((d.sent / maxSent) * chartH, 4);
          const repliedH = Math.max((d.replied / maxSent) * chartH, d.replied > 0 ? 4 : 0);

          return (
            <g key={d.day + i}>
              <rect
                x={x}
                y={chartH - sentH}
                width={barW}
                height={sentH}
                rx="4"
                fill={isLight ? '#6366f1' : '#8D59FF'}
                opacity={d.sent > 0 ? 0.35 : 0.08}
              />
              {d.replied > 0 && (
                <rect
                  x={x + 4}
                  y={chartH - repliedH}
                  width={barW - 8}
                  height={repliedH}
                  rx="3"
                  fill={isLight ? '#10b981' : '#09F647'}
                  opacity="0.9"
                />
              )}
              <text
                x={x + barW / 2}
                y={chartH + 20}
                textAnchor="middle"
                fontSize="11"
                fill={isLight ? '#94a3b8' : 'rgba(255,255,255,0.4)'}
                fontFamily="var(--font-ibm-plex-mono)"
              >
                {d.day}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="flex items-center gap-5 mt-3 pt-3 border-t border-stroke-1/10 text-tagline-4 font-ibm-plex-mono">
        <div className="flex items-center gap-1.5 text-white/60">
          <span className="size-2 rounded-full bg-opai-purple" />
          <span>Outbound Sent</span>
        </div>
        <div className="flex items-center gap-1.5 text-white/60">
          <span className="size-2 rounded-full bg-opai-green" />
          <span>Replies Received</span>
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const { theme } = useTheme();
  const isLight = theme === 'light';

  const [loading, setLoading] = useState(true);
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [priorityEmails, setPriorityEmails] = useState<SyncedMessage[]>([]);

  const card = isLight
    ? 'bg-white border-slate-200/90 shadow-xs'
    : 'bg-background-5 border-stroke-1/10';

  const loadData = async () => {
    try {
      setLoading(true);
      const wsId = await resolveActiveWorkspaceId();
      const [sumData, priData] = await Promise.all([
        getDashboardSummary(wsId || undefined).catch(() => null),
        wsId ? getPriorityMessages(wsId, 1, 6).catch(() => []) : Promise.resolve([]),
      ]);
      setSummary(sumData);
      setPriorityEmails(priData || []);
    } catch (err) {
      console.error('Error loading dashboard:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const greeting = getGreeting();
  const userName = summary?.user_first_name || 'there';

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-12">
      {/* ── HEADER ─────────────────────────────────────────────────────── */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <span className={`font-ibm-plex-mono text-tagline-4 tracking-wider uppercase ${isLight ? 'text-indigo-600 font-semibold' : 'text-opai-cyan'}`}>
              {summary?.organization_name || 'Production Workspace'} • {summary?.workspace_name || 'Main Outreach'}
            </span>
            <h1 className={`font-instrument-serif text-3.5xl sm:text-4xl font-normal mt-0.5 tracking-tight ${isLight ? 'text-slate-900' : 'text-white'}`}>
              {greeting}, {userName}
            </h1>
            <p className={`font-inter-tight text-tagline-3 mt-1 ${isLight ? 'text-slate-500' : 'text-white/60'}`}>
              Live production metrics from authenticated outreach mailboxes and campaign sequences.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={loadData}
              className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-white/5 border border-white/10 font-ibm-plex-mono text-[12px] text-white/80 hover:bg-white/10 hover:text-white transition-all cursor-pointer"
            >
              <RefreshCwIcon className="size-3.5" />
              <span>Refresh Data</span>
            </button>
            <Link
              href="/campaigns"
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 cursor-pointer"
            >
              <PlusIcon className="size-4" />
              <span>New Campaign</span>
            </Link>
          </div>
        </div>
      </RevealAnimation>

      {/* ── KPI METRICS CARDS (Real Data Only) ─────────────────────────── */}
      {loading ? (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
          {Array.from({ length: 6 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.06} instant>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
            {/* Total Leads */}
            <div className={`p-4 rounded-2xl border ${card} transition-all`}>
              <div className="flex items-center justify-between mb-2">
                <span className="font-inter-tight text-tagline-4 text-white/60">Total Leads</span>
                <span className="size-7 rounded-lg bg-opai-cyan/10 text-opai-cyan flex items-center justify-center">
                  <TargetIcon className="size-3.5" />
                </span>
              </div>
              <div className="font-instrument-serif text-3xl font-normal text-white">
                {summary?.total_leads || 0}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block mt-1">
                {summary?.qualified_leads || 0} qualified
              </span>
            </div>

            {/* Active Campaigns */}
            <div className={`p-4 rounded-2xl border ${card} transition-all`}>
              <div className="flex items-center justify-between mb-2">
                <span className="font-inter-tight text-tagline-4 text-white/60">Campaigns</span>
                <span className="size-7 rounded-lg bg-opai-purple/10 text-opai-purple flex items-center justify-center">
                  <SendIcon className="size-3.5" />
                </span>
              </div>
              <div className="font-instrument-serif text-3xl font-normal text-white">
                {summary?.active_campaigns || 0}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block mt-1">
                {summary?.total_campaigns || 0} total created
              </span>
            </div>

            {/* Sent Today */}
            <div className={`p-4 rounded-2xl border ${card} transition-all`}>
              <div className="flex items-center justify-between mb-2">
                <span className="font-inter-tight text-tagline-4 text-white/60">Sent Today</span>
                <span className="size-7 rounded-lg bg-opai-green/10 text-opai-green flex items-center justify-center">
                  <MailIcon className="size-3.5" />
                </span>
              </div>
              <div className="font-instrument-serif text-3xl font-normal text-white">
                {summary?.today_emails_sent || 0}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block mt-1">
                {summary?.total_emails_sent || 0} lifetime
              </span>
            </div>

            {/* Unread & Priority Inbox */}
            <div className={`p-4 rounded-2xl border ${card} transition-all`}>
              <div className="flex items-center justify-between mb-2">
                <span className="font-inter-tight text-tagline-4 text-white/60">Unread Emails</span>
                <span className="size-7 rounded-lg bg-opai-pink/10 text-opai-pink flex items-center justify-center">
                  <MessageSquareIcon className="size-3.5" />
                </span>
              </div>
              <div className="font-instrument-serif text-3xl font-normal text-white">
                {summary?.unread_emails || 0}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-opai-lemon block mt-1">
                {summary?.priority_emails || 0} priority
              </span>
            </div>

            {/* Meetings Requested */}
            <div className={`p-4 rounded-2xl border ${card} transition-all`}>
              <div className="flex items-center justify-between mb-2">
                <span className="font-inter-tight text-tagline-4 text-white/60">Meetings</span>
                <span className="size-7 rounded-lg bg-opai-lemon/10 text-opai-lemon flex items-center justify-center">
                  <CalendarIcon className="size-3.5" />
                </span>
              </div>
              <div className="font-instrument-serif text-3xl font-normal text-white">
                {summary?.meetings_requested || 0}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block mt-1">
                {summary?.pending_followups || 0} follow-ups
              </span>
            </div>

            {/* Pipeline Value */}
            <div className={`p-4 rounded-2xl border ${card} transition-all`}>
              <div className="flex items-center justify-between mb-2">
                <span className="font-inter-tight text-tagline-4 text-white/60">Pipeline</span>
                <span className="size-7 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                  <BriefcaseIcon className="size-3.5" />
                </span>
              </div>
              <div className="font-instrument-serif text-2xl font-normal text-white truncate">
                ${(summary?.pipeline_value || 0).toLocaleString(undefined, { maximumFractionDigits: 0 })}
              </div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block mt-1">
                {summary?.open_opportunities || 0} active deals
              </span>
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* ── PRIORITY INBOX SECTION (Mandatory Dedicated Dashboard Section) ──── */}
      <RevealAnimation delay={0.1} instant>
        <div className={`rounded-3xl border p-6 sm:p-7 ${card}`}>
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
            <div>
              <div className="flex items-center gap-2">
                <span className="size-2 rounded-full bg-opai-green animate-pulse" />
                <h2 className="font-instrument-serif text-2xl text-white font-normal">
                  Priority Inbox
                </h2>
                <span className="font-ibm-plex-mono text-[11px] px-2.5 py-0.5 rounded-full bg-opai-green/10 text-opai-green border border-opai-green/20">
                  AI Classified
                </span>
              </div>
              <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
                Urgent prospect replies, meeting requests, and high-value buying signals.
              </p>
            </div>
            <Link
              href="/inbox"
              className="flex items-center gap-1.5 font-ibm-plex-mono text-tagline-3 text-opai-cyan hover:underline self-start sm:self-auto"
            >
              <span>Full Inbox ({summary?.unread_emails || 0})</span>
              <ArrowRightIcon className="size-3.5" />
            </Link>
          </div>

          {priorityEmails.length === 0 ? (
            <EmptyState
              icon={<MailIcon className="size-6" />}
              title="No Priority Conversations"
              description="Your connected mailboxes have no unaddressed high-priority emails right now. Incoming prospect responses and meeting requests will appear here automatically."
              actionText="Connect a Mailbox"
              actionHref="/settings"
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {priorityEmails.map((email) => {
                const priority = email.analysis?.priority || 'NORMAL';
                const isMeeting = email.analysis?.meeting_requested;
                const isUrgent = priority === 'CRITICAL' || priority === 'HIGH';

                return (
                  <div
                    key={email.id}
                    className="p-5 rounded-2xl border border-white/5 bg-white/[0.02] hover:border-opai-purple/40 hover:bg-white/[0.04] transition-all flex flex-col justify-between space-y-4"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 mb-2">
                        <span
                          className={`font-ibm-plex-mono text-[10px] uppercase font-bold px-2 py-0.5 rounded-md ${
                            isMeeting
                              ? 'bg-opai-lemon/15 text-opai-lemon border border-opai-lemon/30'
                              : isUrgent
                              ? 'bg-rose-500/15 text-rose-400 border border-rose-500/30'
                              : 'bg-opai-green/15 text-opai-green border border-opai-green/30'
                          }`}
                        >
                          {priority.replace('_', ' ')}
                        </span>
                        <span className="font-ibm-plex-mono text-[10px] text-white/40">
                          {email.message_date ? new Date(email.message_date).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : ''}
                        </span>
                      </div>

                      <h4 className="font-inter-tight text-tagline-2 font-semibold text-white truncate">
                        {email.subject}
                      </h4>
                      <p className="font-inter-tight text-tagline-3 text-white/60 line-clamp-2 mt-1">
                        {email.analysis?.short_summary || email.snippet || email.body_text}
                      </p>

                      {email.analysis?.requested_action && (
                        <div className="mt-3 p-2.5 rounded-xl bg-white/[0.03] border border-white/5">
                          <span className="font-ibm-plex-mono text-[10px] text-white/40 block uppercase">
                            Suggested Action:
                          </span>
                          <span className="font-inter-tight text-tagline-4 text-opai-cyan font-medium block">
                            {email.analysis.requested_action}
                          </span>
                        </div>
                      )}
                    </div>

                    <div className="pt-3 border-t border-white/5 flex items-center justify-between gap-2">
                      <span className="font-inter-tight text-tagline-4 text-white/70 truncate">
                        {email.from_name || email.from_email}
                      </span>
                      <Link
                        href={`/inbox?thread=${email.id}`}
                        className="flex items-center gap-1 font-ibm-plex-mono text-[11px] text-opai-green hover:underline shrink-0"
                      >
                        <span>Open Thread</span>
                        <ArrowRightIcon className="size-3" />
                      </Link>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </RevealAnimation>

      {/* ── 2-COLUMN MAIN LAYOUT ───────────────────────────────────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column (2/3) */}
        <div className="lg:col-span-2 space-y-6">
          {/* Email Activity Chart */}
          <RevealAnimation delay={0.12} instant>
            <div className={`rounded-3xl border p-6 sm:p-7 ${card}`}>
              <div className="flex items-center justify-between mb-5">
                <div>
                  <h3 className="font-instrument-serif text-2xl font-normal text-white">
                    Email Activity Volume
                  </h3>
                  <p className="font-inter-tight text-tagline-3 text-white/50 mt-0.5">
                    Live 7-day outbound delivery and inbound reply volume.
                  </p>
                </div>
                <Link
                  href="/analytics"
                  className="flex items-center gap-1.5 font-ibm-plex-mono text-tagline-3 text-opai-cyan hover:underline"
                >
                  <span>Detailed Analytics</span>
                  <ArrowRightIcon className="size-3.5" />
                </Link>
              </div>
              <ActivityBarChart volume={summary?.weekly_volume || []} isLight={isLight} />
            </div>
          </RevealAnimation>

          {/* AI Recommendations */}
          <RevealAnimation delay={0.14} instant>
            <div className={`rounded-3xl border p-6 sm:p-7 ${card}`}>
              <div className="flex items-center gap-2 mb-5">
                <SparklesIcon className="size-5 text-opai-purple" />
                <h3 className="font-instrument-serif text-2xl font-normal text-white">
                  Live AI Recommendations
                </h3>
              </div>

              {!summary?.ai_recommendations || summary.ai_recommendations.length === 0 ? (
                <EmptyState
                  title="All Systems Optimized"
                  description="Your outreach sequences and mailboxes are currently operating smoothly. New optimization tips will appear here as activity develops."
                />
              ) : (
                <div className="space-y-3">
                  {summary.ai_recommendations.map((rec, idx) => (
                    <div
                      key={idx}
                      className="p-4 rounded-2xl border border-white/5 bg-white/[0.02] flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span
                            className={`font-ibm-plex-mono text-[10px] uppercase font-bold px-2 py-0.5 rounded ${
                              rec.priority === 'CRITICAL' || rec.priority === 'HIGH'
                                ? 'bg-rose-500/15 text-rose-400 border border-rose-500/30'
                                : 'bg-opai-purple/15 text-opai-purple border border-opai-purple/30'
                            }`}
                          >
                            {rec.priority}
                          </span>
                          <h4 className="font-inter-tight text-tagline-2 font-semibold text-white">
                            {rec.title}
                          </h4>
                        </div>
                        <p className="font-inter-tight text-tagline-3 text-white/60">
                          {rec.description}
                        </p>
                      </div>

                      {rec.cta && rec.link && (
                        <Link
                          href={rec.link}
                          className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/15 text-white font-inter-tight text-tagline-3 font-semibold transition-all shrink-0 self-start sm:self-center"
                        >
                          {rec.cta}
                        </Link>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </RevealAnimation>
        </div>

        {/* Right Column (1/3): Live Activities */}
        <div className="space-y-6">
          <RevealAnimation delay={0.16} instant>
            <div className={`rounded-3xl border p-6 sm:p-7 ${card}`}>
              <div className="flex items-center justify-between mb-5">
                <h3 className="font-instrument-serif text-2xl font-normal text-white">
                  Real Activity Feed
                </h3>
                <span className="flex items-center gap-1.5">
                  <span className="size-2 rounded-full bg-emerald-500 animate-ping" />
                  <span className="font-ibm-plex-mono text-[10px] text-white/40">Live DB</span>
                </span>
              </div>

              {!summary?.recent_activities || summary.recent_activities.length === 0 ? (
                <EmptyState
                  title="No Recent Activity"
                  description="Real events (mailbox connections, dispatched emails, inbound replies, and imported leads) will be logged here in real time."
                />
              ) : (
                <div className="space-y-4">
                  {summary.recent_activities.map((act) => (
                    <div key={act.id} className="flex gap-3 text-left">
                      <div className="size-8 rounded-xl bg-white/5 border border-white/10 flex items-center justify-center shrink-0 mt-0.5 text-opai-cyan">
                        <ZapIcon className="size-4" />
                      </div>
                      <div className="flex-1 overflow-hidden space-y-0.5">
                        <span className="font-inter-tight text-tagline-3 font-medium text-white/90 block">
                          {act.title}
                        </span>
                        <p className="font-inter-tight text-tagline-4 text-white/50 line-clamp-2">
                          {act.description}
                        </p>
                        <span className="font-ibm-plex-mono text-[10px] text-white/40 block">
                          {act.time}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </RevealAnimation>

          {/* Quick AI Copilot Launcher */}
          <RevealAnimation delay={0.18} instant>
            <div className="p-6 rounded-3xl border border-opai-purple/30 bg-linear-to-br from-opai-purple/10 via-background-5 to-background-5 space-y-4">
              <div className="flex items-center gap-2 text-opai-cyan">
                <BotIcon className="size-5" />
                <span className="font-ibm-plex-mono text-tagline-4 uppercase tracking-wider font-semibold">
                  Sandesh Copilot
                </span>
              </div>
              <h4 className="font-instrument-serif text-2xl text-white font-normal">
                Query your workspace intelligence
              </h4>
              <p className="font-inter-tight text-tagline-3 text-white/60">
                Ask questions about your leads, meeting requests, reply sentiment, or campaign delivery.
              </p>
              <Link
                href="/copilot"
                className="flex items-center justify-center gap-2 w-full py-2.5 rounded-xl bg-opai-purple text-white font-inter-tight text-tagline-3 font-semibold hover:bg-opai-purple/90 transition-all shadow-md cursor-pointer"
              >
                <span>Launch Copilot</span>
                <ArrowRightIcon className="size-4" />
              </Link>
            </div>
          </RevealAnimation>
        </div>
      </div>
    </div>
  );
}
