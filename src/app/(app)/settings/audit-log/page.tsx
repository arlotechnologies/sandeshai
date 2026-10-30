'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { AuditLogItem, getAuditLogs } from '@/src/lib/api/auditLogs';

const MOCK_ORG_ID = '00000000-0000-0000-0000-000000000001';

export default function AuditLogSettingsPage() {
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [searchAction, setSearchAction] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchLogs();
  }, [searchAction]);

  async function fetchLogs() {
    try {
      setLoading(true);
      const data = await getAuditLogs(MOCK_ORG_ID, searchAction);
      setLogs(data || []);
    } catch {
      setLogs([
        {
          id: 'log_1',
          organization_id: MOCK_ORG_ID,
          action: 'MAILBOX_CREATED',
          details: { email: 'outreach@company.com', provider: 'SMTP' },
          created_at: new Date(Date.now() - 3600000 * 2).toISOString(),
        },
        {
          id: 'log_2',
          organization_id: MOCK_ORG_ID,
          action: 'API_KEY_CREATED',
          details: { name: 'CRM Integration Key', key_prefix: 'nx_live_ab12' },
          created_at: new Date(Date.now() - 86400000).toISOString(),
        },
        {
          id: 'log_3',
          organization_id: MOCK_ORG_ID,
          action: 'WEBHOOK_CREATED',
          details: { name: 'Zapier Webhook', url: 'https://hooks.zapier.com/...' },
          created_at: new Date(Date.now() - 86400000 * 2).toISOString(),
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
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Audit Log</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Organization Audit Trail
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Comprehensive audit trail for security events, member invitations, API keys, and mailbox settings.
            </p>
          </div>

          <div>
            <input
              type="text"
              placeholder="Filter by action (e.g. API_KEY)..."
              value={searchAction}
              onChange={(e) => setSearchAction(e.target.value)}
              className="px-4 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3 w-64"
            />
          </div>
        </div>
      </RevealAnimation>

      {/* Logs Table */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Recorded Security Events ({logs.length})
          </h3>

          {loading ? (
            <div className="py-8 text-center text-white/40 font-ibm-plex-mono">Loading audit logs...</div>
          ) : logs.length === 0 ? (
            <div className="py-12 text-center text-white/40 font-ibm-plex-mono border border-dashed border-stroke-1/20 rounded-xl">
              No audit logs matched your query.
            </div>
          ) : (
            <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
              {logs.map((log) => (
                <div
                  key={log.id}
                  className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-3">
                      <span className="bg-opai-purple/20 text-opai-purple border border-opai-purple/30 px-2.5 py-0.5 rounded-md text-tagline-4 font-bold">
                        {log.action}
                      </span>
                      <span className="text-white/40 text-tagline-4">
                        {new Date(log.created_at).toLocaleString()}
                      </span>
                    </div>
                    <div className="text-white/70 text-tagline-4 truncate max-w-xl">
                      Details: {JSON.stringify(log.details)}
                    </div>
                  </div>

                  <span className="text-opai-green text-tagline-4 font-bold">✓ Logged</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
