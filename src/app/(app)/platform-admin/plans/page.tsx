'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getPublicPlans, Plan } from '@/src/lib/api/plans';

export default function PlatformAdminPlansPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchPlans();
  }, []);

  async function fetchPlans() {
    try {
      setLoading(true);
      const data = await getPublicPlans();
      setPlans(data || []);
    } catch {
      setPlans([
        { id: '1', code: 'FREE', name: 'Free Starter', description: 'Solo founders', currency: 'USD', monthly_price: 0, features: { mailboxes: 2 } },
        { id: '2', code: 'STARTER', name: 'Growth Starter', description: 'Growing outreach', currency: 'USD', monthly_price: 4900, features: { mailboxes: 5 } },
        { id: '3', code: 'PRO', name: 'Professional Scale', description: 'AI intelligence', currency: 'USD', monthly_price: 14900, features: { mailboxes: 20 } },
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
              <span className="text-opai-purple">Plans</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              SaaS Plan Catalog & Limit Configuration
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Configure public SaaS plans, pricing, and resource entitlement thresholds.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {/* Plans List */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4 font-ibm-plex-mono">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Active Product Plans ({plans.length})
          </h3>

          <div className="space-y-3 text-tagline-3">
            {plans.map((p) => (
              <div
                key={p.id}
                className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex items-center justify-between"
              >
                <div>
                  <div className="flex items-center gap-3">
                    <span className="text-white font-bold font-inter-tight text-tagline-2">{p.name}</span>
                    <span className="bg-opai-purple/20 text-opai-purple px-2 py-0.5 rounded text-tagline-4 font-bold">
                      {p.code}
                    </span>
                  </div>
                  <div className="text-white/40 text-tagline-4 mt-0.5">{p.description}</div>
                </div>

                <div className="text-right">
                  <div className="font-bold text-white">${(p.monthly_price / 100).toFixed(0)} / mo</div>
                  <div className="text-opai-green text-tagline-4 font-bold">ACTIVE</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
