import { defaultMetadata } from '@/src/utils/generateMetaData';
import { Metadata } from 'next';

export const metadata: Metadata = {
  ...defaultMetadata,
  title: 'Privacy Policy  Sandesh AI',
  description: 'Privacy policy placeholder for legal review prior to platform production deployment.',
};

export default function PrivacyPage() {
  return (
    <main className="py-20 max-w-4xl mx-auto px-4 space-y-6">
      <h1 className="font-instrument-serif text-4xl text-white font-normal">Privacy Policy</h1>
      <p className="font-ibm-plex-mono text-tagline-3 text-opai-purple">
        NOTICE: Legal Placeholder  Subject to final SaaS owner legal review before production launch.
      </p>
      <div className="space-y-4 font-inter-tight text-tagline-3 text-white/80 border-t border-stroke-1/10 pt-6">
        <p>
          Sandesh AI values user privacy and multi-tenant data isolation. All workspace customer data is encrypted in transit and at rest.
        </p>
        <p>
          1. Data Processing: Information submitted to AI lead scoring and outreach campaigns remains strictly isolated to your workspace tenant.
        </p>
        <p>
          2. Credential Security: Passwords and mailbox credentials are stored using server-side Fernet encryption. Plaintext secrets are never logged.
        </p>
      </div>
    </main>
  );
}
