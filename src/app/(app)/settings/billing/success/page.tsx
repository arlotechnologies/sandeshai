'use client';

import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';

export default function BillingSuccessPage() {
  return (
    <div className="py-20 max-w-2xl mx-auto text-center space-y-6">
      <RevealAnimation delay={0.05} instant>
        <div className="p-8 rounded-3xl bg-background-5 border border-opai-green/30 space-y-4">
          <div className="w-16 h-16 rounded-full bg-opai-green/20 text-opai-green flex items-center justify-center text-3xl font-bold mx-auto border border-opai-green/30">
            ✓
          </div>

          <h1 className="font-instrument-serif text-4xl text-white font-normal">
            Subscription Confirmed!
          </h1>
          <p className="font-inter-tight text-tagline-3 text-white/70">
            Your payment has been processed successfully. Your plan entitlements have been activated for your organization.
          </p>

          <div className="pt-4 flex justify-center gap-4 font-ibm-plex-mono text-tagline-3">
            <Link
              href="/settings/billing"
              className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-bold hover:opacity-90"
            >
              View Billing Dashboard
            </Link>
            <Link
              href="/dashboard"
              className="px-5 py-2.5 rounded-xl bg-background-6 text-white border border-stroke-1/20 font-bold hover:bg-background-5"
            >
              Go to Dashboard
            </Link>
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
