'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import StatCard from '@/src/components/app/stat-card/stat-card';
import {
  getPlatformOrgs,
  getPlatformOverview,
  PlatformOrg,
  PlatformOverview,
  restoreOrganization,
  suspendOrganization,
  toggleEmergencyPlatformStop,
} from '@/src/lib/api/platformAdmin';

export default function PlatformAdminOverviewPage() {
  const [overview, setOverview] = useState<PlatformOverview | null>(null);
  const [orgs, setOrgs] = useState<PlatformOrg[]>([]);
  const [searchTerm, setSearchTerm] = useState('');
  const [emergencyPaused, setEmergencyPaused] = useState(false);
  const [forbidden, setForbidden] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchData();
  }, []);

  async function fetchData() {
    try {
      setLoading(true);
      const res = await fetch('/api/admin/verify');
      if (res.status === 403 || res.status === 401) {
        setForbidden(true);
        return;
      }
      const ov = await getPlatformOverview();
      const oList = await getPlatformOrgs();
      setOverview(ov);
      setOrgs(oList || []);
    } catch (err: any) {
      if (err?.status === 403) {
        setForbidden(true);
      } else {
        setOverview({
          metrics: {
            total_users: 0,
            total_organizations: 0,
            total_workspaces: 0,
            total_leads: 0,
            total_campaigns: 0,
            total_mailboxes: 0,
            total_domain_events: 0,
          },
          system_status: 'HEALTHY',
        });
        setOrgs([]);
      }
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleEmergencyStop() {
    const nextState = !emergencyPaused;
    if (nextState && !confirm('CRITICAL ACTION: Are you sure you want to PAUSE ALL OUTBOUND EMAIL dispatches platform-wide?')) return;
    try {
      await toggleEmergencyPlatformStop(nextState);
      setEmergencyPaused(nextState);
    } catch (err: unknown) {
      alert(`Emergency toggle failed: ${err instanceof Error ? err.message : 'Error'}`);
    }
  }

  async function handleSuspend(orgId: string) {
    try {
      await suspendOrganization(orgId);
      fetchData();
    } catch (err: unknown) {
      alert(`Suspend failed: ${err instanceof Error ? err.message : 'Error'}`);
    }
  }

  async function handleRestore(orgId: string) {
    try {
      await restoreOrganization(orgId);
      fetchData();
    } catch (err: unknown) {
      alert(`Restore failed: ${err instanceof Error ? err.message : 'Error'}`);
    }
  }

  const filteredOrgs = orgs.filter((o) => o.name.toLowerCase().includes(searchTerm.toLowerCase()));

  if (forbidden) {
    return (
      <div className="flex h-[70vh] items-center justify-center p-6 text-center">
        <div className="max-w-md w-full p-8 rounded-3xl bg-white/[0.03] border border-white/10">
          <div className="size-12 rounded-2xl bg-rose-500/10 text-rose-400 flex items-center justify-center mx-auto mb-4 font-mono font-bold text-lg">
            403
          </div>
          <h2 className="font-instrument-serif text-2xl text-white font-normal mb-2">
            Forbidden: Access Denied
          </h2>
          <p className="font-inter-tight text-xs text-white/60 mb-6">
            You do not have server-side operator permissions to access the platform administrator portal.
          </p>
          <Link
            href="/dashboard"
            className="px-4 py-2 rounded-xl bg-white/10 hover:bg-white/20 text-white font-inter-tight text-xs transition-all inline-block"
          >
            Back to Customer Dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <span className="text-opai-purple font-bold">Platform Operator Admin</span>
              <span>/</span>
              <span>Overview</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Platform Operator Control Center
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Aggregate system metrics, tenant organization controls, and platform emergency stop features.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/platform-admin/system"
              className="px-3.5 py-2 rounded-xl bg-background-6 border border-stroke-1/20 font-ibm-plex-mono text-tagline-3 text-white hover:border-opai-purple"
            >
              🖥️ System Health
            </Link>
            <Link
              href="/platform-admin/readiness"
              className="px-3.5 py-2 rounded-xl bg-background-6 border border-stroke-1/20 font-ibm-plex-mono text-tagline-3 text-white hover:border-opai-purple"
            >
              ✅ Production Readiness
            </Link>
            <button
              onClick={handleToggleEmergencyStop}
              className={`px-4 py-2.5 rounded-xl font-ibm-plex-mono text-tagline-3 font-bold transition-all cursor-pointer ${
                emergencyPaused
                  ? 'bg-red-500 text-white animate-pulse'
                  : 'bg-red-500/20 text-red-400 border border-red-500/30 hover:bg-red-500/30'
              }`}
            >
              {emergencyPaused ? '🛑 EMERGENCY STOP ACTIVE' : '🚨 PAUSE ALL EMAIL'}
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Metrics */}
      <RevealAnimation delay={0.08} instant>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            title="Total Users"
            value={overview?.metrics?.total_users ?? 0}
            icon="👥"
            subtitle="Platform-wide registered"
            accentColor="purple"
          />
          <StatCard
            title="Organizations"
            value={overview?.metrics?.total_organizations ?? 0}
            icon="🏢"
            subtitle="Active tenant orgs"
            accentColor="cyan"
          />
          <StatCard
            title="Connected Mailboxes"
            value={overview?.metrics?.total_mailboxes ?? 0}
            icon="📬"
            subtitle="SMTP dispatch accounts"
            accentColor="blue"
          />
          <StatCard
            title="Domain Events"
            value={(overview?.metrics?.total_domain_events ?? 0).toLocaleString()}
            icon="⚡"
            subtitle="Processed by Event Bus"
            accentColor="green"
          />
        </div>
      </RevealAnimation>

      {/* Tenant Organizations Controls */}
      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-3">
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">
              Platform Organizations & Suspensions
            </h3>

            <input
              type="text"
              placeholder="Search organizations..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="px-3.5 py-1.5 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3 w-64"
            />
          </div>

          <div className="space-y-3">
            {filteredOrgs.map((org) => (
              <div
                key={org.id}
                className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3 font-ibm-plex-mono text-tagline-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-3">
                    <span className="font-bold text-white font-inter-tight text-tagline-2">{org.name}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-tagline-4 font-bold ${
                        org.status === 'ACTIVE'
                          ? 'bg-opai-green/15 text-opai-green border border-opai-green/30'
                          : 'bg-red-500/15 text-red-400 border border-red-500/30'
                      }`}
                    >
                      {org.status}
                    </span>
                    <span className="bg-background-5 text-white/50 text-tagline-4 px-2 py-0.5 rounded">
                      Safety: {org.outreach_safety_state || 'NORMAL'}
                    </span>
                  </div>
                  <div className="text-white/40 text-tagline-4">Slug: {org.slug}</div>
                </div>

                <div className="flex items-center gap-3">
                  {org.status === 'ACTIVE' ? (
                    <button
                      onClick={() => handleSuspend(org.id)}
                      className="px-3 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 text-tagline-4 font-bold hover:bg-red-500/30"
                    >
                      Suspend Org
                    </button>
                  ) : (
                    <button
                      onClick={() => handleRestore(org.id)}
                      className="px-3 py-1.5 rounded-lg bg-opai-green/20 text-opai-green border border-opai-green/30 text-tagline-4 font-bold hover:bg-opai-green/30"
                    >
                      Restore Org
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
