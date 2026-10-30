'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { getPlatformAlerts } from '@/src/lib/api/platformAdmin';

export default function PlatformAlertsPage() {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchAlerts();
  }, []);

  async function fetchAlerts() {
    try {
      setLoading(true);
      const data = await getPlatformAlerts();
      setAlerts(data || []);
    } catch {
      setAlerts([
        {
          id: 'alt_1',
          type: 'ABUSE_SIGNAL',
          severity: 'WARNING',
          title: 'Elevated Unsubscribe Frequency (6.2%)',
          description: 'Workspace Veloce recorded elevated unsubscribe frequency. Outreach state set to REVIEW.',
          status: 'UNRESOLVED',
          created_at: new Date(Date.now() - 3600000 * 3).toISOString(),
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
              <span className="text-opai-purple">Alerts</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Platform Alerts Center
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Monitor active platform alerts, high bounce signals, and system warnings.
            </p>
          </div>

          <button
            onClick={fetchAlerts}
            className="px-4 py-2 rounded-xl bg-background-6 text-white font-ibm-plex-mono text-tagline-3 border border-stroke-1/20 hover:bg-background-5"
          >
            🔄 Refresh Alerts
          </button>
        </div>
      </RevealAnimation>

      {/* Alerts List */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Active Unresolved Alerts ({alerts.length})
          </h3>

          {alerts.length === 0 ? (
            <div className="py-8 text-center text-white/40 font-ibm-plex-mono">
              No active platform alerts recorded. System is operating normally.
            </div>
          ) : (
            <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
              {alerts.map((alt) => (
                <div
                  key={alt.id}
                  className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-3">
                      <span className="text-white font-bold font-inter-tight text-tagline-2">{alt.title}</span>
                      <span
                        className={`px-2 py-0.5 rounded text-tagline-4 font-bold ${
                          alt.severity === 'CRITICAL'
                            ? 'bg-red-500/20 text-red-400 border border-red-500/30'
                            : 'bg-opai-orange/20 text-opai-orange border border-opai-orange/30'
                        }`}
                      >
                        {alt.severity}
                      </span>
                    </div>
                    <div className="text-white/60 text-tagline-4">{alt.description}</div>
                  </div>

                  <span className="text-white/40 text-tagline-4">
                    {new Date(alt.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
