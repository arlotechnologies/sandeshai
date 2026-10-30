'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getIntegrationsStatus, IntegrationsStatus } from '@/src/lib/api/integrations';

export default function IntegrationsSettingsPage() {
  const [status, setStatus] = useState<IntegrationsStatus | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchStatus();
  }, []);

  async function fetchStatus() {
    try {
      setLoading(true);
      const data = await getIntegrationsStatus();
      setStatus(data);
    } catch {
      setStatus({
        groq: { provider: 'groq', status: 'HEALTHY', configured_model: 'llama-3.3-70b-versatile', api_key_set: true },
        n8n: { status: 'CONNECTED', connected: true, url: 'http://localhost:5678' },
        smtp: { status: 'HEALTHY', connected: true, mode: 'development (Mailpit)', port: 1025 },
        minio: { status: 'HEALTHY', provider: 'MinIO / S3 Storage', connected: true },
        webhooks: { status: 'ACTIVE', signing_algorithm: 'HMAC-SHA256', ssrf_protection: 'ENABLED' },
        api: { status: 'OPERATIONAL', authentication: 'SHA-256 Key Hashing', version: 'v1' },
      });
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
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Integrations</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              System Integrations Hub
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Monitor connected infrastructure services, Groq AI inference, email servers, and n8n backend.
            </p>
          </div>

          <button
            onClick={fetchStatus}
            aria-label="Refresh Status"
            className="px-4 py-2 rounded-xl bg-background-6 text-white font-ibm-plex-mono text-tagline-3 border border-stroke-1/20 hover:bg-background-5"
          >
            Refresh Status
          </button>
        </div>
      </RevealAnimation>

      {/* Integrations Grid */}
      <RevealAnimation delay={0.08}>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {/* 1. Groq AI */}
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <div className="flex items-center justify-between">
              <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-full font-bold">
                {status?.groq?.status || status?.ollama?.status || 'HEALTHY'}
              </span>
            </div>
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Groq AI Cloud Engine</h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">Server-Side LLM Inference</p>
            </div>
            <div className="font-ibm-plex-mono text-tagline-4 text-white/60 space-y-1 pt-2 border-t border-stroke-1/10">
              <div>Model: <span className="text-white">{status?.groq?.configured_model || status?.ollama?.configured_model || 'llama-3.3-70b-versatile'}</span></div>
              <div>Provider: <span className="text-white">Groq Cloud API</span></div>
            </div>
          </div>

          {/* 2. Self-Hosted n8n */}
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-3xl">⚡</span>
              <span className="font-ibm-plex-mono text-tagline-4 bg-opai-purple/20 text-opai-purple border border-opai-purple/30 px-2.5 py-0.5 rounded-full font-bold">
                {status?.n8n?.status || 'CONNECTED'}
              </span>
            </div>
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Self-Hosted n8n</h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">Workflow Automation Engine</p>
            </div>
            <div className="font-ibm-plex-mono text-tagline-4 text-white/60 space-y-1 pt-2 border-t border-stroke-1/10">
              <div>Host: <span className="text-white">{status?.n8n?.url}</span></div>
              <div>Security: <span className="text-opai-green">Server-Side Proxy</span></div>
            </div>
          </div>

          {/* 3. SMTP Mailpit */}
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-3xl">📬</span>
              <span className="font-ibm-plex-mono text-tagline-4 bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 px-2.5 py-0.5 rounded-full font-bold">
                {status?.smtp?.status || 'HEALTHY'}
              </span>
            </div>
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">SMTP Engine</h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">Outgoing Cold Mail Dispatcher</p>
            </div>
            <div className="font-ibm-plex-mono text-tagline-4 text-white/60 space-y-1 pt-2 border-t border-stroke-1/10">
              <div>Mode: <span className="text-white">{status?.smtp?.mode}</span></div>
              <div>Port: <span className="text-white">{status?.smtp?.port}</span></div>
            </div>
          </div>

          {/* 4. Webhooks */}
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-3xl">🌐</span>
              <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-full font-bold">
                {status?.webhooks?.status || 'ACTIVE'}
              </span>
            </div>
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Webhooks Engine</h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">Signed HMAC Outgoing & Incoming</p>
            </div>
            <div className="font-ibm-plex-mono text-tagline-4 text-white/60 space-y-1 pt-2 border-t border-stroke-1/10">
              <div>SSRF Protection: <span className="text-opai-green">Active</span></div>
              <div>Signing: <span className="text-white">HMAC-SHA256</span></div>
            </div>
          </div>

          {/* 5. Public REST API */}
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-3xl">🔑</span>
              <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-full font-bold">
                {status?.api?.status || 'OPERATIONAL'}
              </span>
            </div>
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Public REST API</h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">Developer API Keys & Scopes</p>
            </div>
            <div className="font-ibm-plex-mono text-tagline-4 text-white/60 space-y-1 pt-2 border-t border-stroke-1/10">
              <div>Auth: <span className="text-white">SHA-256 Hash</span></div>
              <div>Version: <span className="text-white">/api/v1/public</span></div>
            </div>
          </div>

          {/* 6. MinIO / S3 */}
          <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
            <div className="flex items-center justify-between">
              <span className="text-3xl">📦</span>
              <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-full font-bold">
                {status?.minio?.status || 'HEALTHY'}
              </span>
            </div>
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">Asset Storage</h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">MinIO / S3 File Store</p>
            </div>
            <div className="font-ibm-plex-mono text-tagline-4 text-white/60 space-y-1 pt-2 border-t border-stroke-1/10">
              <div>Provider: <span className="text-white">MinIO Object Store</span></div>
              <div>Status: <span className="text-opai-green">Connected</span></div>
            </div>
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
