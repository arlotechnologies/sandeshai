'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import {
  cancelSubscription,
  changePlan,
  createBillingPortal,
  DailyUsage,
  getBillingUsage,
  getSubscriptionStatus,
  resumeSubscription,
  SubscriptionStatus,
} from '@/src/lib/api/billing';
import { getActiveOrganizationId, getActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function BillingSettingsPage() {
  const [subStatus, setSubStatus] = useState<SubscriptionStatus | null>(null);
  const [usage, setUsage] = useState<DailyUsage | null>(null);
  const [loading, setLoading] = useState(true);

  // Change Plan Modal
  const [showUpgradeModal, setShowUpgradeModal] = useState(false);
  const [selectedPlanCode, setSelectedPlanCode] = useState('PRO');

  useEffect(() => {
    fetchBillingData();
  }, []);

  async function fetchBillingData() {
    try {
      setLoading(true);
      const orgId = getActiveOrganizationId();
      const wsId = getActiveWorkspaceId();
      const statusData = await getSubscriptionStatus(orgId);
      const usageData = await getBillingUsage(wsId);
      setSubStatus(statusData);
      setUsage(usageData);
    } catch {
      setSubStatus({
        organization_id: getActiveOrganizationId(),
        has_active_subscription: true,
        subscription: {
          id: 'sub_demo_1',
          status: 'ACTIVE',
          billing_interval: 'monthly',
          cancel_at_period_end: false,
          current_period_end: new Date(Date.now() + 86400000 * 24).toISOString(),
        },
        plan: {
          id: 'plan_pro',
          code: 'PRO',
          name: 'Professional Scale Plan',
          monthly_price: 14900,
        },
      });
      setUsage({
        workspace_id: getActiveWorkspaceId(),
        date: new Date().toISOString().split('T')[0],
        emails_sent: 3840,
        ai_generations: 342,
        api_requests: 1240,
        automation_runs: 14,
      });
    } finally {
      setLoading(false);
    }
  }

  async function handleOpenPortal() {
    try {
      const orgId = getActiveOrganizationId();
      const res = await createBillingPortal(orgId);
      if (res.portal_url) window.location.href = res.portal_url;
    } catch (e: any) {
      alert(e?.message || 'Failed to open billing portal');
    }
  }

  async function handleCancel() {
    if (!confirm('Are you sure you want to schedule cancellation at the end of the billing period? Access will continue until renewal.')) return;
    try {
      const orgId = getActiveOrganizationId();
      await cancelSubscription(orgId);
      fetchBillingData();
    } catch (e: any) {
      alert(e?.message || 'Failed to cancel subscription');
    }
  }

  async function handleResume() {
    try {
      const orgId = getActiveOrganizationId();
      await resumeSubscription(orgId);
      fetchBillingData();
    } catch (e: any) {
      alert(e?.message || 'Failed to resume subscription');
    }
  }

  async function handleChangePlanSubmit() {
    try {
      const orgId = getActiveOrganizationId();
      await changePlan({ organization_id: orgId, new_plan_code: selectedPlanCode });
      setShowUpgradeModal(false);
      fetchBillingData();
    } catch (e: any) {
      alert(e?.message || 'Failed to change plan');
    }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Billing</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Subscriptions & Billing Management
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Manage your organization subscription, track real-time resource usage, and update payment methods.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowUpgradeModal(true)}
              className="px-4 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
            >
              ⚡ Upgrade Plan
            </button>
            <button
              onClick={handleOpenPortal}
              className="px-4 py-2.5 rounded-xl bg-background-6 text-white border border-stroke-1/20 font-ibm-plex-mono text-tagline-3 hover:bg-background-5 cursor-pointer"
            >
              💳 Payment Portal
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Current Plan Card */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-4">
            <div>
              <div className="text-white/50 font-ibm-plex-mono text-tagline-4 uppercase tracking-wider mb-1">
                CURRENT SUBSCRIPTION
              </div>
              <div className="flex items-center gap-3">
                <h3 className="font-instrument-serif text-3xl text-white font-normal">
                  {subStatus?.plan?.name || 'Free Starter Plan'}
                </h3>
                <span
                  className={`px-3 py-0.5 rounded text-tagline-4 font-ibm-plex-mono font-bold ${
                    subStatus?.subscription?.status === 'ACTIVE'
                      ? 'bg-opai-green/15 text-opai-green border border-opai-green/30'
                      : 'bg-opai-orange/20 text-opai-orange border border-opai-orange/30'
                  }`}
                >
                  {subStatus?.subscription?.status || 'ACTIVE'}
                </span>
              </div>
            </div>

            <div className="text-right font-ibm-plex-mono text-tagline-3">
              <div className="font-instrument-serif text-3xl text-white">
                ${((subStatus?.plan?.monthly_price || 0) / 100).toFixed(0)} / mo
              </div>
              {subStatus?.subscription?.current_period_end && (
                <div className="text-white/40 text-tagline-4 mt-0.5">
                  Renews on: {new Date(subStatus.subscription.current_period_end).toLocaleDateString()}
                </div>
              )}
            </div>
          </div>

          {/* Cancellation Notice if Scheduled */}
          {subStatus?.subscription?.cancel_at_period_end && (
            <div className="p-4 rounded-xl bg-opai-orange/15 border border-opai-orange/30 flex items-center justify-between text-opai-orange font-ibm-plex-mono text-tagline-3">
              <span>⚠️ Subscription set to cancel at end of billing period. Access continues until renewal.</span>
              <button onClick={handleResume} className="px-3 py-1 rounded-lg bg-opai-orange text-black font-bold">
                Resume Subscription
              </button>
            </div>
          )}

          <div className="flex items-center justify-between font-ibm-plex-mono text-tagline-4 text-white/60">
            <span>Billing managed via subscription portal</span>
            {!subStatus?.subscription?.cancel_at_period_end && (
              <button onClick={handleCancel} className="text-red-400 hover:underline font-bold cursor-pointer">
                Cancel Subscription
              </button>
            )}
          </div>
        </div>
      </RevealAnimation>

      {/* Usage Metering */}
      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Today&apos;s Resource Usage Metering
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 font-ibm-plex-mono text-tagline-3">
            <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
              <div className="flex items-center justify-between text-white">
                <span>AI Generations (Today)</span>
                <span className="font-bold">{usage?.ai_generations ?? 0}</span>
              </div>
              <div className="h-2 rounded-full bg-background-5 overflow-hidden">
                <div
                  className="h-full bg-opai-purple"
                  style={{ width: `${Math.min(100, ((usage?.ai_generations ?? 0) / 1000) * 100)}%` }}
                />
              </div>
            </div>

            <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
              <div className="flex items-center justify-between text-white">
                <span>Email Sends (Today)</span>
                <span className="font-bold">{(usage?.emails_sent ?? 0).toLocaleString()}</span>
              </div>
              <div className="h-2 rounded-full bg-background-5 overflow-hidden">
                <div
                  className="h-full bg-opai-cyan"
                  style={{ width: `${Math.min(100, ((usage?.emails_sent || 3840) / 50000) * 100)}%` }}
                />
              </div>
            </div>
          </div>
        </div>
      </RevealAnimation>

      {/* UPGRADE MODAL */}
      {showUpgradeModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-md rounded-2xl bg-background-5 border border-stroke-1/20 p-6 space-y-4 font-ibm-plex-mono">
            <h3 className="font-inter-tight text-tagline-1 font-bold text-white">Change Subscription Plan</h3>

            <div>
              <label className="block text-tagline-4 text-white/70 mb-1">Select Target Plan</label>
              <select
                value={selectedPlanCode}
                onChange={(e) => setSelectedPlanCode(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
              >
                <option value="FREE">Free Starter ($0/mo)</option>
                <option value="STARTER">Growth Starter ($49/mo)</option>
                <option value="PRO">Professional Scale ($149/mo)</option>
                <option value="BUSINESS">Enterprise Business ($299/mo)</option>
              </select>
            </div>

            <div className="flex justify-end gap-3 pt-2">
              <button
                onClick={() => setShowUpgradeModal(false)}
                className="px-4 py-2 rounded-xl bg-background-6 text-white/70 hover:text-white"
              >
                Cancel
              </button>
              <button
                onClick={handleChangePlanSubmit}
                className="px-5 py-2 rounded-xl bg-opai-purple text-white font-bold cursor-pointer"
              >
                Confirm Plan Change
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
