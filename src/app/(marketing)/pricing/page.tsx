'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getPublicPlans, Plan } from '@/src/lib/api/plans';
import { createCheckoutSession } from '@/src/lib/api/billing';
import { getActiveOrganizationId } from '@/src/lib/auth-helpers';

export default function PublicPricingPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [interval, setInterval] = useState<'monthly' | 'yearly'>('monthly');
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
        {
          id: 'p_free',
          code: 'FREE',
          name: 'Free Starter',
          description: 'Essential outreach tools for solo founders.',
          currency: 'USD',
          monthly_price: 0,
          yearly_price: 0,
          features: { mailboxes: 2, monthly_email_sends: 1000, ai_generations: 50, active_campaigns: 2 },
        },
        {
          id: 'p_starter',
          code: 'STARTER',
          name: 'Growth Starter',
          description: 'Ideal for growing outreach teams scaling conversations.',
          currency: 'USD',
          monthly_price: 4900,
          yearly_price: 47000,
          trial_days: 14,
          features: { mailboxes: 5, monthly_email_sends: 10000, ai_generations: 500, active_campaigns: 10 },
        },
        {
          id: 'p_pro',
          code: 'PRO',
          name: 'Professional Scale',
          description: 'Advanced AI intelligence, higher limits & CRM automation.',
          currency: 'USD',
          monthly_price: 14900,
          yearly_price: 143000,
          trial_days: 14,
          features: { mailboxes: 20, monthly_email_sends: 50000, ai_generations: 3000, active_campaigns: 50 },
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleSelectPlan(planCode: string) {
    if (planCode === 'FREE') {
      window.location.href = '/sign-up';
      return;
    }

    try {
      const orgId = getActiveOrganizationId();
      const session = await createCheckoutSession({
        organization_id: orgId,
        plan_code: planCode,
        billing_interval: interval,
        success_url: `${window.location.origin}/settings/billing/success`,
        cancel_url: `${window.location.origin}/settings/billing`,
      });
      if (session.checkout_url) {
        window.location.href = session.checkout_url;
      }
    } catch {
      window.location.href = '/sign-up';
    }
  }

  return (
    <main className="py-20 max-w-7xl mx-auto px-4 space-y-12">
      {/* Title */}
      <RevealAnimation delay={0.05} instant>
        <div className="text-center space-y-4 max-w-3xl mx-auto">
          <h1 className="font-instrument-serif text-5xl text-white font-normal">
            Simple, Transparent Pricing for AI Outreach
          </h1>
          <p className="font-inter-tight text-tagline-2 text-white/70">
            Scale prospect research, AI copy generation, and multichannel sequences with predictable plans.
          </p>

          {/* Monthly / Yearly Toggle */}
          <div className="pt-4 flex items-center justify-center gap-3 font-ibm-plex-mono text-tagline-3">
            <button
              onClick={() => setInterval('monthly')}
              className={`px-4 py-2 rounded-xl transition-all ${
                interval === 'monthly'
                  ? 'bg-opai-purple text-white font-bold'
                  : 'bg-background-6 text-white/60 hover:text-white'
              }`}
            >
              Monthly Billing
            </button>
            <button
              onClick={() => setInterval('yearly')}
              className={`px-4 py-2 rounded-xl transition-all flex items-center gap-2 ${
                interval === 'yearly'
                  ? 'bg-opai-purple text-white font-bold'
                  : 'bg-background-6 text-white/60 hover:text-white'
              }`}
            >
              <span>Yearly Billing</span>
              <span className="bg-opai-green/20 text-opai-green border border-opai-green/30 text-[10px] px-2 py-0.5 rounded">
                SAVE 20%
              </span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Plans Cards */}
      <RevealAnimation delay={0.08}>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {plans.map((p) => {
            const price = interval === 'yearly' && p.yearly_price ? p.yearly_price / 1200 : p.monthly_price / 100;
            const isPopular = p.code === 'PRO';

            return (
              <div
                key={p.id}
                className={`p-8 rounded-3xl bg-background-5 border flex flex-col justify-between space-y-6 relative transition-all ${
                  isPopular
                    ? 'border-opai-purple ring-2 ring-opai-purple/30 bg-gradient-to-b from-background-5 to-opai-purple/10'
                    : 'border-stroke-1/10 hover:border-stroke-1/30'
                }`}
              >
                {isPopular && (
                  <div className="absolute -top-3.5 left-1/2 -translate-x-1/2 bg-opai-purple text-white font-ibm-plex-mono text-[11px] font-bold px-3 py-1 rounded-full uppercase tracking-wider">
                    MOST POPULAR
                  </div>
                )}

                <div className="space-y-4">
                  <div>
                    <h3 className="font-instrument-serif text-3xl text-white font-normal">{p.name}</h3>
                    <p className="font-inter-tight text-tagline-4 text-white/60 mt-1 min-h-[40px]">
                      {p.description}
                    </p>
                  </div>

                  <div className="pt-2">
                    <span className="font-instrument-serif text-5xl text-white font-normal">
                      ${price.toFixed(0)}
                    </span>
                    <span className="font-ibm-plex-mono text-tagline-4 text-white/50 ml-2">
                      / month {interval === 'yearly' && '(billed annually)'}
                    </span>
                  </div>

                  <div className="border-t border-stroke-1/10 pt-4 space-y-2.5 font-ibm-plex-mono text-tagline-4 text-white/80">
                    <div className="flex items-center gap-2">
                      <span className="text-opai-green font-bold">✓</span>
                      <span>{p.features?.mailboxes == null ? 'Unlimited' : p.features.mailboxes.toLocaleString()} Connected Mailboxes</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-opai-green font-bold">✓</span>
                      <span>{p.features?.monthly_email_sends == null ? 'Unlimited' : p.features.monthly_email_sends.toLocaleString()} Monthly Emails</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-opai-green font-bold">✓</span>
                      <span>{p.features?.ai_generations == null ? 'Unlimited' : p.features.ai_generations.toLocaleString()} AI Generations</span>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-opai-green font-bold">✓</span>
                      <span>{p.features?.active_campaigns == null ? 'Unlimited' : p.features.active_campaigns.toLocaleString()} Active Campaigns</span>
                    </div>
                  </div>
                </div>

                <button
                  onClick={() => handleSelectPlan(p.code)}
                  className={`w-full py-3 rounded-xl font-ibm-plex-mono text-tagline-3 font-bold transition-all cursor-pointer ${
                    isPopular
                      ? 'bg-opai-purple text-white hover:opacity-90'
                      : 'bg-background-6 text-white border border-stroke-1/20 hover:border-white/40'
                  }`}
                >
                  {p.code === 'FREE' ? 'Start Free' : p.trial_days ? `Start ${p.trial_days}-Day Trial` : 'Upgrade Now'}
                </button>
              </div>
            );
          })}
        </div>
      </RevealAnimation>
    </main>
  );
}
