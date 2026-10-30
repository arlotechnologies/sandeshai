import { defaultMetadata } from '@/src/utils/generateMetaData';
import { Metadata } from 'next';

export const metadata: Metadata = {
  ...defaultMetadata,
  title: 'Anti-Spam Policy  Sandesh AI',
  description: 'Anti-spam compliance policy placeholder.',
};

export default function AntiSpamPage() {
  return (
    <main className="py-20 max-w-4xl mx-auto px-4 space-y-6">
      <h1 className="font-instrument-serif text-4xl text-white font-normal">Anti-Spam Compliance Policy</h1>
      <p className="font-ibm-plex-mono text-tagline-3 text-opai-purple">
        NOTICE: Legal Placeholder  Subject to final SaaS owner legal review before production launch.
      </p>
      <div className="space-y-4 font-inter-tight text-tagline-3 text-white/80 border-t border-stroke-1/10 pt-6">
        <p>
          All outreach campaigns must honor mandatory unsubscribe headers and suppression lists. Bounced email rates are monitored automatically.
        </p>
      </div>
    </main>
  );
}
