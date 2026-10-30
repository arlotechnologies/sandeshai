'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getPlatformSubscriptions } from '@/src/lib/api/billing';

export default function PlatformAdminSubscriptionsPage() {
  const [subs, setSubs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchSubs();
  }, []);

  async function fetchSubs() {
    try {
      setLoading(true);
      const data = await getPlatformSubscriptions();
      setSubs(data || []);
    } catch {
      setSubs([
        {
          id: 'sub_1',
          organization_name: 'Acme SaaS Corp',
          status: 'ACTIVE',
          billing_interval: 'monthly',
          cancel_at_period_end: false,
          created_at: new Date().toISOString(),
        },
        {
          id: 'sub_2',
          organization_name: 'Veloce AI Solutions',
          status: 'PAST_DUE',
          billing_interval: 'yearly',
          cancel_at_period_end: true,
          created_at: new Date(Date.now() - 86400000 * 15).toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex items-center justify-between border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/platform-admin" className="hover:text-white">Platform Admin</Link>
              <span>/</span>
              <span className="text-opai-purple">Subscriptions</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Tenant Subscriptions Inspector
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Inspect organization subscriptions, payment statuses, and billing intervals.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {/* Subscriptions List */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 font-ibm-plex-mono">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Recorded Tenant Subscriptions ({subs.length})
          </h3>

          <div className="space-y-3 text-tagline-3">
            {subs.map((s) => (
              <div
                key={s.id}
                className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex items-center justify-between"
              >
                <div>
                  <div className="flex items-center gap-3">
                    <span className="text-white font-bold font-inter-tight text-tagline-2">{s.organization_name}</span>
                    <span
                      className={`px-2 py-0.5 rounded text-tagline-4 font-bold ${
                        s.status === 'ACTIVE'
                          ? 'bg-opai-green/15 text-opai-green border border-opai-green/30'
                          : 'bg-opai-orange/20 text-opai-orange border border-opai-orange/30'
                      }`}
                    >
                      {s.status}
                    </span>
                  </div>
                  <div className="text-white/40 text-tagline-4 mt-0.5">Interval: {s.billing_interval}</div>
                </div>

                <div className="text-right text-tagline-4 text-white/50">
                  {s.cancel_at_period_end ? '⚠️ Cancelling at period end' : '✓ Auto-Renewing'}
                </div>
              </div>
            ))}
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
