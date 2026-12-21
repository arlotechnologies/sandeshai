'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { apiRequest } from '@/src/lib/api/client';

interface AdminPlan {
  id: string;
  code: string;
  name: string;
  description?: string;
  status: string;
  is_public: boolean;
  monthly_price: number;
  yearly_price?: number;
}

export default function PlatformAdminPlansPage() {
  const [plans, setPlans] = useState<AdminPlan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchPlans();
  }, []);

  async function fetchPlans() {
    try {
      setLoading(true);
      setError(null);
      const data = await apiRequest<AdminPlan[]>('/platform-admin/plans');
      setPlans(data || []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load plans (admin privileges required).');
      setPlans([]);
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
