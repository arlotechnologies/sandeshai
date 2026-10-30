import { defaultMetadata } from '@/src/utils/generateMetaData';
import { Metadata } from 'next';

export const metadata: Metadata = {
  ...defaultMetadata,
  title: 'Terms of Service  Sandesh AI',
  description: 'Terms of service placeholder for legal review.',
};

export default function TermsPage() {
  return (
    <main className="py-20 max-w-4xl mx-auto px-4 space-y-6">
      <h1 className="font-instrument-serif text-4xl text-white font-normal">Terms of Service</h1>
      <p className="font-ibm-plex-mono text-tagline-3 text-opai-purple">
        NOTICE: Legal Placeholder  Subject to final SaaS owner legal review before production launch.
      </p>
      <div className="space-y-4 font-inter-tight text-tagline-3 text-white/80 border-t border-stroke-1/10 pt-6">
        <p>
          By using Sandesh AI, you agree to comply with workspace access rules, security guidelines, and applicable outreach regulations.
        </p>
      </div>
    </main>
  );
}
