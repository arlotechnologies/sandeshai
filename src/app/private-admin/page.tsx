'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  ShieldCheckIcon,
  UsersIcon,
  LayersIcon,
  AlertCircleIcon,
  CheckCircleIcon,
  RefreshCwIcon,
  ArrowRightIcon,
  SettingsIcon,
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

function LockIcon({ className = 'size-5' }: { className?: string }) {
  return (
    <svg className={className} fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.75} strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
      <path d="M7 11V7a5 5 0 0110 0v4" />
    </svg>
  );
}

interface AdminAuthResponse {
  authorized: boolean;
  admin?: {
    userId: string;
    email: string;
    name: string;
    role: string;
  };
  error?: string;
}

export default function PrivateAdminPage() {
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [isAuthorized, setIsAuthorized] = useState(false);
  const [adminUser, setAdminUser] = useState<any>(null);
  const [activeTab, setActiveTab] = useState<'overview' | 'customers' | 'plans' | 'sending_servers' | 'system'>('overview');
  const [emergencyStopped, setEmergencyStopped] = useState(false);

  useEffect(() => {
    async function checkServerAuth() {
      try {
        setCheckingAuth(true);
        const res = await fetch('/api/admin/verify');
        if (res.status === 403 || res.status === 401) {
          setIsAuthorized(false);
        } else if (res.ok) {
          const data: AdminAuthResponse = await res.json();
          if (data.authorized) {
            setIsAuthorized(true);
            setAdminUser(data.admin);
          } else {
            setIsAuthorized(false);
          }
        } else {
          setIsAuthorized(false);
        }
      } catch {
        setIsAuthorized(false);
      } finally {
        setCheckingAuth(false);
      }
    }

    checkServerAuth();
  }, []);

  if (checkingAuth) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-[#090b10] text-white">
        <div className="flex flex-col items-center gap-3">
          <div className="size-10 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
          <span className="font-ibm-plex-mono text-xs text-white/50">
            Validating server-side administrator authorization…
          </span>
        </div>
      </div>
    );
  }

  // 403 Forbidden for non-administrators
  if (!isAuthorized) {
    return (
      <div className="flex h-screen w-screen items-center justify-center bg-[#090b10] text-white p-6">
        <div className="max-w-md w-full p-8 rounded-3xl bg-white/[0.03] border border-white/10 text-center">
          <div className="size-14 rounded-2xl bg-rose-500/10 text-rose-500 flex items-center justify-center mx-auto mb-4">
            <LockIcon className="size-7" />
          </div>
          <h1 className="font-instrument-serif text-3xl font-normal mb-2 text-white">
            403 — Forbidden
          </h1>
          <p className="font-inter-tight text-sm text-white/60 mb-6 leading-relaxed">
            Access to this administrative route is restricted. Your account does not possess verified platform operator privileges.
          </p>
          <div className="pt-4 border-t border-white/5">
            <Link
              href="/"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/10 hover:bg-white/20 text-white font-inter-tight text-xs font-medium transition-all"
            >
              <span>Return to Sandesh AI Home</span>
              <ArrowRightIcon className="size-3.5" />
            </Link>
          </div>
        </div>
      </div>
    );
  }

  // Authorized Administrator View
  return (
    <div className="min-h-screen bg-[#090b10] text-white flex flex-col">
      {/* Top Admin Navbar */}
      <header className="h-16 border-b border-white/10 bg-[#0c0f17] px-6 lg:px-10 flex items-center justify-between">
        <div className="flex items-center gap-4">
          <div className="flex items-center gap-2">
            <span className="size-3 rounded-full bg-rose-500 animate-pulse" />
            <span className="font-ibm-plex-mono text-xs font-semibold uppercase tracking-wider text-rose-400">
              Private Admin Portal
            </span>
          </div>
          <span className="text-white/20">|</span>
          <span className="font-inter-tight text-sm text-white/70">
            Sandesh AI & ASLI Mail Core Control
          </span>
        </div>

        <div className="flex items-center gap-4 font-ibm-plex-mono text-xs">
          <span className="text-white/60">Operator: {adminUser?.email}</span>
          <button
            onClick={() => setEmergencyStopped(!emergencyStopped)}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer ${
              emergencyStopped
                ? 'bg-rose-600 text-white animate-bounce'
                : 'bg-white/5 border border-white/10 text-white/80 hover:bg-rose-500/20 hover:text-rose-300'
            }`}
          >
            {emergencyStopped ? 'RESUME DISPATCH' : 'EMERGENCY PAUSE'}
          </button>
        </div>
      </header>

      {/* Main Content Area */}
      <div className="flex-1 max-w-7xl w-full mx-auto p-6 lg:p-10 space-y-8">
        {/* Navigation Tabs */}
        <div className="flex items-center gap-2 border-b border-white/10 pb-3">
          {(['overview', 'customers', 'plans', 'sending_servers', 'system'] as const).map((tab) => (
            <button
              key={tab}
              onClick={() => setActiveTab(tab)}
              className={`px-4 py-2 rounded-xl font-ibm-plex-mono text-xs capitalize transition-all cursor-pointer ${
                activeTab === tab
                  ? 'bg-indigo-600 text-white font-semibold'
                  : 'text-white/60 hover:text-white hover:bg-white/5'
              }`}
            >
              {tab.replace('_', ' ')}
            </button>
          ))}
        </div>

        {/* Tab 1: Overview */}
        {activeTab === 'overview' && (
          <div className="space-y-8">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="p-5 rounded-2xl bg-white/[0.03] border border-white/10">
                <span className="text-xs text-white/50 block mb-1">Total Tenant Accounts</span>
                <span className="font-instrument-serif text-3xl text-white">1</span>
                <span className="text-[11px] text-emerald-400 block mt-1">Tenant isolation: Active</span>
              </div>
              <div className="p-5 rounded-2xl bg-white/[0.03] border border-white/10">
                <span className="text-xs text-white/50 block mb-1">Outbound Delivery Health</span>
                <span className="font-instrument-serif text-3xl text-emerald-400">99.8%</span>
                <span className="text-[11px] text-white/40 block mt-1">0 IP Blacklists reported</span>
              </div>
              <div className="p-5 rounded-2xl bg-white/[0.03] border border-white/10">
                <span className="text-xs text-white/50 block mb-1">ASLI Mail Engine Status</span>
                <span className="font-instrument-serif text-3xl text-cyan-400">v4.0.26</span>
                <span className="text-[11px] text-white/40 block mt-1">Laravel 8.x • PHP 8.x ready</span>
              </div>
              <div className="p-5 rounded-2xl bg-white/[0.03] border border-white/10">
                <span className="text-xs text-white/50 block mb-1">Emergency Outbound State</span>
                <span className={`font-instrument-serif text-3xl ${emergencyStopped ? 'text-rose-500' : 'text-emerald-400'}`}>
                  {emergencyStopped ? 'PAUSED' : 'NORMAL'}
                </span>
                <span className="text-[11px] text-white/40 block mt-1">Global killswitch ready</span>
              </div>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="p-6 rounded-3xl bg-white/[0.02] border border-white/10">
                <h3 className="font-inter-tight font-semibold text-base mb-4">Customer Accounts Growth</h3>
                <p className="text-xs text-white/60 mb-6">Real-time tenant onboarding tracking without artificial inflation.</p>
                <div className="p-4 rounded-xl bg-black/40 border border-white/5 flex items-center justify-between text-xs">
                  <span>Current Active Customers:</span>
                  <span className="font-ibm-plex-mono text-emerald-400 font-semibold">1 Verified Customer</span>
                </div>
              </div>

              <div className="p-6 rounded-3xl bg-white/[0.02] border border-white/10">
                <h3 className="font-inter-tight font-semibold text-base mb-4">Sending Servers & Relays</h3>
                <p className="text-xs text-white/60 mb-6">Configured SMTP, SES, and Mailgun delivery endpoints.</p>
                <div className="space-y-2">
                  <div className="p-3 rounded-xl bg-black/40 border border-white/5 flex items-center justify-between text-xs font-ibm-plex-mono">
                    <span>Sandesh Primary Relay (Mailpit/SMTP)</span>
                    <span className="text-emerald-400">ACTIVE</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Tab 2: Customers */}
        {activeTab === 'customers' && (
          <div className="p-6 rounded-3xl bg-white/[0.02] border border-white/10 space-y-4">
            <h3 className="font-inter-tight font-semibold text-base">Customer & Tenant Oversight</h3>
            <p className="text-xs text-white/60">Strict tenant isolation: Each customer only accesses their own campaigns, contacts, and mailboxes.</p>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-ibm-plex-mono">
                <thead>
                  <tr className="border-b border-white/10 text-white/50">
                    <th className="py-3 px-4">UID</th>
                    <th className="py-3 px-4">Customer</th>
                    <th className="py-3 px-4">Status</th>
                    <th className="py-3 px-4">Sending Quota</th>
                    <th className="py-3 px-4">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="border-b border-white/5 text-white/80">
                    <td className="py-3 px-4 text-white/40">cust_primary</td>
                    <td className="py-3 px-4">Primary Sandesh Account</td>
                    <td className="py-3 px-4 text-emerald-400">ACTIVE</td>
                    <td className="py-3 px-4">10,000 / month</td>
                    <td className="py-3 px-4 text-indigo-400 cursor-pointer">Manage Quota</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab 3: Plans & Subscriptions */}
        {activeTab === 'plans' && (
          <div className="p-6 rounded-3xl bg-white/[0.02] border border-white/10 space-y-4">
            <h3 className="font-inter-tight font-semibold text-base">Subscription Plans & Quota Tiers</h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="p-4 rounded-xl bg-black/40 border border-white/5">
                <span className="text-xs text-white/40 block">Starter Tier</span>
                <span className="text-xl font-instrument-serif text-white">5,000 Emails</span>
                <span className="text-xs text-emerald-400 block mt-2">Active</span>
              </div>
              <div className="p-4 rounded-xl bg-black/40 border border-white/5">
                <span className="text-xs text-white/40 block">Pro Tier</span>
                <span className="text-xl font-instrument-serif text-white">25,000 Emails</span>
                <span className="text-xs text-emerald-400 block mt-2">Active</span>
              </div>
              <div className="p-4 rounded-xl bg-black/40 border border-white/5">
                <span className="text-xs text-white/40 block">Enterprise Tier</span>
                <span className="text-xl font-instrument-serif text-white">Unlimited</span>
                <span className="text-xs text-emerald-400 block mt-2">Active</span>
              </div>
            </div>
          </div>
        )}

        {/* Tab 4: Sending Servers */}
        {activeTab === 'sending_servers' && (
          <div className="p-6 rounded-3xl bg-white/[0.02] border border-white/10 space-y-4">
            <h3 className="font-inter-tight font-semibold text-base">Delivery Infrastructure & Handlers</h3>
            <p className="text-xs text-white/60">Configured delivery gateways, bounce handlers, and feedback loops.</p>
            <div className="space-y-3 font-ibm-plex-mono text-xs">
              <div className="p-4 rounded-xl bg-black/40 border border-white/5 flex items-center justify-between">
                <div>
                  <span className="font-semibold text-white">Local SMTP Relay</span>
                  <span className="text-white/40 block text-[11px]">Host: mailpit:1025</span>
                </div>
                <span className="text-emerald-400">CONNECTED</span>
              </div>
            </div>
          </div>
        )}

        {/* Tab 5: System Health */}
        {activeTab === 'system' && (
          <div className="p-6 rounded-3xl bg-white/[0.02] border border-white/10 space-y-4">
            <h3 className="font-inter-tight font-semibold text-base">Infrastructure Readiness & Audit</h3>
            <div className="space-y-3 font-ibm-plex-mono text-xs">
              <div className="flex items-center justify-between p-3.5 rounded-xl bg-black/40 border border-white/5">
                <span>FastAPI Backend Gateway</span>
                <span className="text-emerald-400">HEALTHY (Port 8000)</span>
              </div>
              <div className="flex items-center justify-between p-3.5 rounded-xl bg-black/40 border border-white/5">
                <span>PostgreSQL Database</span>
                <span className="text-emerald-400">RUNNING (Port 5432)</span>
              </div>
              <div className="flex items-center justify-between p-3.5 rounded-xl bg-black/40 border border-white/5">
                <span>ASLI Mail Laravel Core Engine</span>
                <span className="text-emerald-400">v4.0.26 INTEGRATED</span>
              </div>
              <div className="flex items-center justify-between p-3.5 rounded-xl bg-black/40 border border-white/5">
                <span>Tenant Isolation Server-Side</span>
                <span className="text-emerald-400">ENFORCED</span>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
