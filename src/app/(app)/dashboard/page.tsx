'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { useTheme } from '@/src/context/ThemeContext';
import { AsliMailDashboardData } from '@/src/app/api/asli-mail/dashboard/route';
import ArchivedDashboardPage from '@/src/app/(app)/dashboard-archived/page';
import {
  SendIcon,
  UsersIcon,
  LayersIcon,
  FileTextIcon,
  TrendingUpIcon,
  ShieldCheckIcon,
  RefreshCwIcon,
  PlusIcon,
  ArrowRightIcon,
  CheckCircleIcon,
  AlertCircleIcon,
  ZapIcon,
  MailIcon,
} from '@/src/components/shared/icons/untitled-icons';

function ServerIcon({ className = 'size-5' }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round">
      <rect x="2" y="2" width="20" height="8" rx="2" ry="2" />
      <rect x="2" y="14" width="20" height="8" rx="2" ry="2" />
      <line x1="6" y1="6" x2="6.01" y2="6" />
      <line x1="6" y1="18" x2="6.01" y2="18" />
    </svg>
  );
}

/**
 * ROLLBACK MECHANISM:
 * To revert to the previous Sandesh AI dashboard at any time without deleting files,
 * simply change USE_LEGACY_DASHBOARD to true.
 * The original dashboard implementation remains fully preserved at /dashboard-archived.
 */
const USE_LEGACY_DASHBOARD = false;

export default function DashboardPage() {
  if (USE_LEGACY_DASHBOARD) {
    return <ArchivedDashboardPage />;
  }

  return <AsliMailCustomerDashboard />;
}

function AsliMailCustomerDashboard() {
  const { theme } = useTheme();
  const isLight = theme === 'light';

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<AsliMailDashboardData | null>(null);

  const cardBg = isLight
    ? 'bg-white border-slate-200/90 shadow-xs'
    : 'bg-[#0f131a] border-white/10';

  const subCardBg = isLight
    ? 'bg-slate-50/80 border-slate-200'
    : 'bg-white/[0.03] border-white/5';

  const loadDashboardData = async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await fetch('/api/asli-mail/dashboard');
      if (!res.ok) {
        throw new Error(`Service returned HTTP ${res.status}`);
      }
      const json: AsliMailDashboardData = await res.json();
      setData(json);
    } catch (err: any) {
      console.error('[Dashboard Error]:', err);
      setError('Sandesh AI mail services are temporarily unavailable. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDashboardData();
  }, []);

  const greeting = getGreeting();

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-16">
      {/* ── HEADER ─────────────────────────────────────────────────────── */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full font-ibm-plex-mono text-[11px] font-medium ${
                isLight ? 'bg-indigo-50 text-indigo-700 border border-indigo-200' : 'bg-indigo-500/10 text-indigo-400 border border-indigo-500/20'
              }`}>
                <span className="size-1.5 rounded-full bg-emerald-500 animate-pulse" />
                Sandesh AI Active Workspace
              </span>
              <span className="font-ibm-plex-mono text-[11px] text-white/40">•</span>
              <span className="font-ibm-plex-mono text-[11px] text-white/60">
                {data?.customer?.email || 'Loading workspace…'}
              </span>
            </div>
            <h1 className={`font-instrument-serif text-3.5xl sm:text-4xl font-normal tracking-tight ${isLight ? 'text-slate-900' : 'text-white'}`}>
              {greeting}, {data?.customer?.name || 'Customer'}
            </h1>
            <p className={`font-inter-tight text-tagline-3 mt-1 ${isLight ? 'text-slate-500' : 'text-white/60'}`}>
              Manage your campaigns, subscriber lists, deliverability quotas, and high-volume email operations.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={loadDashboardData}
              disabled={loading}
              className={`flex items-center gap-2 px-3.5 py-2 rounded-xl font-ibm-plex-mono text-[12px] transition-all cursor-pointer ${
                isLight
                  ? 'bg-slate-100 border border-slate-300 text-slate-700 hover:bg-slate-200'
                  : 'bg-white/5 border border-white/10 text-white/80 hover:bg-white/10 hover:text-white'
              }`}
            >
              <RefreshCwIcon className={`size-3.5 ${loading ? 'animate-spin' : ''}`} />
              <span>Refresh</span>
            </button>
            <Link
              href="/campaigns"
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 text-white font-inter-tight text-tagline-3 font-semibold hover:bg-indigo-500 transition-all shadow-md active:scale-95 cursor-pointer"
            >
              <PlusIcon className="size-4" />
              <span>Create Campaign</span>
            </Link>
          </div>
        </div>
      </RevealAnimation>

      {/* ── ERROR STATE (Graceful degradation) ────────────────────────── */}
      {error && (
        <div className="p-4 rounded-xl bg-amber-500/10 border border-amber-500/20 text-amber-400 text-sm flex items-center justify-between">
          <span>{error}</span>
          <button
            onClick={loadDashboardData}
            className="underline hover:text-amber-300 font-ibm-plex-mono text-xs cursor-pointer"
          >
            Retry Connection
          </button>
        </div>
      )}

      {/* ── ASLI MAIL QUOTA BOX ────────────────────────────────────────── */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.05} instant>
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className={`font-inter-tight text-base font-semibold ${isLight ? 'text-slate-800' : 'text-white'}`}>
                Operational Quotas & Resource Allocation
              </h2>
              <span className={`font-ibm-plex-mono text-[11px] ${isLight ? 'text-slate-500' : 'text-white/40'}`}>
                Live Account Allocation
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {/* 1. Sending Credits */}
              <div className={`p-5 rounded-2xl border ${cardBg} flex flex-col justify-between`}>
                <div className="flex items-center justify-between mb-3">
                  <span className="font-inter-tight text-sm font-medium text-white/70">Sending Quota</span>
                  <span className="size-8 rounded-lg bg-indigo-500/10 text-indigo-400 flex items-center justify-center">
                    <SendIcon className="size-4" />
                  </span>
                </div>
                <div>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="font-instrument-serif text-3xl text-white">
                      {(data?.quotas?.sendingCreditsUsed || 0).toLocaleString()}
                    </span>
                    <span className="font-ibm-plex-mono text-xs text-white/40">
                      / {data?.quotas?.sendingCreditsLimit === -1 ? '∞' : (data?.quotas?.sendingCreditsLimit || 10000).toLocaleString()}
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                    <div
                      className="h-full bg-indigo-500 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(0, data?.quotas?.sendingCreditsUsedPercentage || 0))}%` }}
                    />
                  </div>
                  <div className="flex justify-between items-center mt-2 text-[11px] font-ibm-plex-mono text-white/40">
                    <span>Credits Used</span>
                    <span>{Math.round(data?.quotas?.sendingCreditsUsedPercentage || 0)}%</span>
                  </div>
                </div>
              </div>

              {/* 2. Subscriber Lists */}
              <div className={`p-5 rounded-2xl border ${cardBg} flex flex-col justify-between`}>
                <div className="flex items-center justify-between mb-3">
                  <span className="font-inter-tight text-sm font-medium text-white/70">Subscriber Lists</span>
                  <span className="size-8 rounded-lg bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                    <LayersIcon className="size-4" />
                  </span>
                </div>
                <div>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="font-instrument-serif text-3xl text-white">
                      {(data?.quotas?.listsCount || 0).toLocaleString()}
                    </span>
                    <span className="font-ibm-plex-mono text-xs text-white/40">
                      / {data?.quotas?.maxLists === -1 ? '∞' : (data?.quotas?.maxLists || 50).toLocaleString()}
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                    <div
                      className="h-full bg-emerald-500 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(0, data?.quotas?.listsUsedPercentage || 0))}%` }}
                    />
                  </div>
                  <div className="flex justify-between items-center mt-2 text-[11px] font-ibm-plex-mono text-white/40">
                    <span>Contact Segments</span>
                    <span>{Math.round(data?.quotas?.listsUsedPercentage || 0)}%</span>
                  </div>
                </div>
              </div>

              {/* 3. Campaigns */}
              <div className={`p-5 rounded-2xl border ${cardBg} flex flex-col justify-between`}>
                <div className="flex items-center justify-between mb-3">
                  <span className="font-inter-tight text-sm font-medium text-white/70">Active Campaigns</span>
                  <span className="size-8 rounded-lg bg-cyan-500/10 text-cyan-400 flex items-center justify-center">
                    <MailIcon className="size-4" />
                  </span>
                </div>
                <div>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="font-instrument-serif text-3xl text-white">
                      {(data?.quotas?.campaignsCount || 0).toLocaleString()}
                    </span>
                    <span className="font-ibm-plex-mono text-xs text-white/40">
                      / {data?.quotas?.maxCampaigns === -1 ? '∞' : (data?.quotas?.maxCampaigns || 100).toLocaleString()}
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                    <div
                      className="h-full bg-cyan-500 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(0, data?.quotas?.campaignsUsedPercentage || 0))}%` }}
                    />
                  </div>
                  <div className="flex justify-between items-center mt-2 text-[11px] font-ibm-plex-mono text-white/40">
                    <span>Dispatched Sequences</span>
                    <span>{Math.round(data?.quotas?.campaignsUsedPercentage || 0)}%</span>
                  </div>
                </div>
              </div>

              {/* 4. Total Subscribers */}
              <div className={`p-5 rounded-2xl border ${cardBg} flex flex-col justify-between`}>
                <div className="flex items-center justify-between mb-3">
                  <span className="font-inter-tight text-sm font-medium text-white/70">Total Subscribers</span>
                  <span className="size-8 rounded-lg bg-pink-500/10 text-pink-400 flex items-center justify-center">
                    <UsersIcon className="size-4" />
                  </span>
                </div>
                <div>
                  <div className="flex items-baseline justify-between mb-1.5">
                    <span className="font-instrument-serif text-3xl text-white">
                      {(data?.quotas?.subscribersCount || 0).toLocaleString()}
                    </span>
                    <span className="font-ibm-plex-mono text-xs text-white/40">
                      / {data?.quotas?.maxSubscribers === -1 ? '∞' : (data?.quotas?.maxSubscribers || 25000).toLocaleString()}
                    </span>
                  </div>
                  <div className="w-full h-2 rounded-full bg-white/5 overflow-hidden">
                    <div
                      className="h-full bg-pink-500 rounded-full transition-all duration-500"
                      style={{ width: `${Math.min(100, Math.max(0, data?.quotas?.subscribersUsedPercentage || 0))}%` }}
                    />
                  </div>
                  <div className="flex justify-between items-center mt-2 text-[11px] font-ibm-plex-mono text-white/40">
                    <span>Audience Capacity</span>
                    <span>{Math.round(data?.quotas?.subscribersUsedPercentage || 0)}%</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* ── 2-COLUMN SECTION: RECENT CAMPAIGNS & LIST GROWTH ─────────── */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* RECENT CAMPAIGNS (No Demo Data: Real or Empty State) */}
        <div className={`p-6 rounded-3xl border ${cardBg} flex flex-col justify-between`}>
          <div>
            <div className="flex items-center justify-between mb-6 pb-4 border-b border-white/5">
              <div className="flex items-center gap-2.5">
                <span className="size-8 rounded-xl bg-indigo-500/10 text-indigo-400 flex items-center justify-center">
                  <SendIcon className="size-4" />
                </span>
                <div>
                  <h3 className={`font-inter-tight font-semibold text-base ${isLight ? 'text-slate-900' : 'text-white'}`}>
                    Recently Sent Campaigns
                  </h3>
                  <p className="font-inter-tight text-xs text-white/50">
                    Live delivery, open rates, and engagement statistics
                  </p>
                </div>
              </div>
              <Link
                href="/campaigns"
                className="font-ibm-plex-mono text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1"
              >
                <span>View All</span>
                <ArrowRightIcon className="size-3" />
              </Link>
            </div>

            {(!data?.recentCampaigns || data.recentCampaigns.length === 0) ? (
              <div className="py-12 px-4 text-center flex flex-col items-center">
                <div className="size-12 rounded-2xl bg-white/5 flex items-center justify-center text-white/40 mb-3">
                  <SendIcon className="size-6" />
                </div>
                <h4 className="font-inter-tight text-base font-medium text-white mb-1">
                  No sent campaigns yet
                </h4>
                <p className="font-inter-tight text-xs text-white/50 max-w-sm mb-5">
                  Launch your first high-deliverability email campaign to track open rates, click tracking, and conversions.
                </p>
                <Link
                  href="/campaigns"
                  className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 font-ibm-plex-mono text-xs text-white hover:bg-white/10 transition-all flex items-center gap-2"
                >
                  <PlusIcon className="size-3.5" />
                  <span>Create First Campaign</span>
                </Link>
              </div>
            ) : (
              <div className="space-y-3">
                {data.recentCampaigns.map((camp) => (
                  <div
                    key={camp.uid}
                    className={`p-4 rounded-xl border ${subCardBg} flex items-center justify-between`}
                  >
                    <div>
                      <h4 className="font-inter-tight font-medium text-sm text-white">{camp.name}</h4>
                      <p className="font-inter-tight text-xs text-white/50 truncate max-w-xs">{camp.subject}</p>
                    </div>
                    <div className="flex items-center gap-4 text-xs font-ibm-plex-mono">
                      <span className="text-white/60">{camp.deliveredCount} sent</span>
                      <span className="text-emerald-400">{camp.openRate}% open</span>
                      <span className="text-indigo-400">{camp.clickRate}% click</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="mt-6 pt-4 border-t border-white/5 flex items-center justify-between text-xs text-white/40 font-ibm-plex-mono">
            <span>Tracking Engine: Sandesh ASLI Core</span>
            <span>Real-time webhook updates</span>
          </div>
        </div>

        {/* LIST GROWTH & AUDIENCE HEALTH (No Demo Data: Real or Empty State) */}
        <div className={`p-6 rounded-3xl border ${cardBg} flex flex-col justify-between`}>
          <div>
            <div className="flex items-center justify-between mb-6 pb-4 border-b border-white/5">
              <div className="flex items-center gap-2.5">
                <span className="size-8 rounded-xl bg-emerald-500/10 text-emerald-400 flex items-center justify-center">
                  <TrendingUpIcon className="size-4" />
                </span>
                <div>
                  <h3 className={`font-inter-tight font-semibold text-base ${isLight ? 'text-slate-900' : 'text-white'}`}>
                    List Growth & Audience Health
                  </h3>
                  <p className="font-inter-tight text-xs text-white/50">
                    Contact volume, verification rates, and list retention
                  </p>
                </div>
              </div>
              <Link
                href="/leads"
                className="font-ibm-plex-mono text-xs text-emerald-400 hover:text-emerald-300 flex items-center gap-1"
              >
                <span>Manage Lists</span>
                <ArrowRightIcon className="size-3" />
              </Link>
            </div>

            {(!data?.quotas?.listsCount || data.quotas.listsCount === 0) ? (
              <div className="py-12 px-4 text-center flex flex-col items-center">
                <div className="size-12 rounded-2xl bg-white/5 flex items-center justify-center text-white/40 mb-3">
                  <UsersIcon className="size-6" />
                </div>
                <h4 className="font-inter-tight text-base font-medium text-white mb-1">
                  No subscriber lists created yet
                </h4>
                <p className="font-inter-tight text-xs text-white/50 max-w-sm mb-5">
                  Import contacts via CSV or build dedicated segmented lists to start outbound sending.
                </p>
                <Link
                  href="/leads"
                  className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 font-ibm-plex-mono text-xs text-white hover:bg-white/10 transition-all flex items-center gap-2"
                >
                  <PlusIcon className="size-3.5" />
                  <span>Import Subscribers</span>
                </Link>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex items-center justify-between p-3.5 rounded-xl bg-white/[0.02] border border-white/5">
                  <div>
                    <span className="font-inter-tight text-xs text-white/50 block">Audience Total</span>
                    <span className="font-instrument-serif text-2xl text-white">
                      {(data?.quotas?.subscribersCount || 0).toLocaleString()}
                    </span>
                  </div>
                  <div className="text-right">
                    <span className="font-inter-tight text-xs text-white/50 block">Active Lists</span>
                    <span className="font-instrument-serif text-2xl text-emerald-400">
                      {data?.quotas?.listsCount || 0}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </div>

          <div className="mt-6 pt-4 border-t border-white/5 flex items-center justify-between text-xs text-white/40 font-ibm-plex-mono">
            <span>List Cleaning: Automated</span>
            <span>Bounce Filter: Active</span>
          </div>
        </div>
      </div>

      {/* ── SENDING INFRASTRUCTURE & AUTOMATIONS ──────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Mailbox / Relay Health */}
        <div className={`p-5 rounded-2xl border ${cardBg}`}>
          <div className="flex items-center justify-between mb-4">
            <span className="font-inter-tight text-sm font-medium text-white/70">Sending Relays</span>
            <span className="size-7 rounded-lg bg-indigo-500/10 text-indigo-400 flex items-center justify-center">
              <ServerIcon className="size-3.5" />
            </span>
          </div>
          <div className="space-y-3">
            {data?.sendingServers && data.sendingServers.length > 0 ? (
              data.sendingServers.map((srv) => (
                <div key={srv.uid} className={`p-3 rounded-xl border ${subCardBg} flex items-center justify-between text-xs`}>
                  <div className="flex items-center gap-2">
                    <span className="size-2 rounded-full bg-emerald-500" />
                    <div>
                      <p className="font-inter-tight font-medium text-white">{srv.name}</p>
                      <span className="font-ibm-plex-mono text-[10px] text-white/40">{srv.type} Relay</span>
                    </div>
                  </div>
                  <span className="font-ibm-plex-mono text-[10px] text-emerald-400 uppercase">{srv.status}</span>
                </div>
              ))
            ) : (
              <p className="text-xs text-white/40 font-inter-tight">No sending server configured.</p>
            )}
          </div>
        </div>

        {/* Automated Workflows */}
        <div className={`p-5 rounded-2xl border ${cardBg}`}>
          <div className="flex items-center justify-between mb-4">
            <span className="font-inter-tight text-sm font-medium text-white/70">Automations & Funnels</span>
            <span className="size-7 rounded-lg bg-amber-500/10 text-amber-400 flex items-center justify-center">
              <ZapIcon className="size-3.5" />
            </span>
          </div>
          <div className="text-center py-4">
            <span className="font-instrument-serif text-3xl text-white block mb-1">
              {data?.automationsCount || 0}
            </span>
            <p className="font-inter-tight text-xs text-white/50 mb-3">
              Triggered sequence automations running
            </p>
            <Link
              href="/automations"
              className="inline-flex items-center gap-1 font-ibm-plex-mono text-xs text-amber-400 hover:text-amber-300"
            >
              <span>Build Automation</span>
              <ArrowRightIcon className="size-3" />
            </Link>
          </div>
        </div>

        {/* Email Templates */}
        <div className={`p-5 rounded-2xl border ${cardBg}`}>
          <div className="flex items-center justify-between mb-4">
            <span className="font-inter-tight text-sm font-medium text-white/70">Email Templates</span>
            <span className="size-7 rounded-lg bg-pink-500/10 text-pink-400 flex items-center justify-center">
              <FileTextIcon className="size-3.5" />
            </span>
          </div>
          <div className="text-center py-4">
            <span className="font-instrument-serif text-3xl text-white block mb-1">
              {data?.templatesCount || 0}
            </span>
            <p className="font-inter-tight text-xs text-white/50 mb-3">
              Saved responsive email templates
            </p>
            <Link
              href="/templates"
              className="inline-flex items-center gap-1 font-ibm-plex-mono text-xs text-pink-400 hover:text-pink-300"
            >
              <span>Template Builder</span>
              <ArrowRightIcon className="size-3" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

function getGreeting() {
  const h = new Date().getHours();
  if (h < 12) return 'Good morning';
  if (h < 17) return 'Good afternoon';
  return 'Good evening';
}
