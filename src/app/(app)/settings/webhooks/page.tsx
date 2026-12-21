'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import {
  WebhookDeliveryLog,
  WebhookEndpoint,
  createWebhook,
  deleteWebhook,
  getWebhookDeliveries,
  getWebhooks,
  replayWebhookDelivery,
  testWebhook,
  updateWebhook,
} from '@/src/lib/api/webhooks';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function WebhooksSettingsPage() {
  const [workspaceId, setWorkspaceId] = useState('');
  const [webhooks, setWebhooks] = useState<WebhookEndpoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  // Create Modal
  const [showModal, setShowModal] = useState(false);
  const [name, setName] = useState('Primary Customer Webhook');
  const [url, setUrl] = useState('https://customer-system.example/webhook');
  const [eventsCsv, setEventsCsv] = useState('email.*,LEAD_CREATED,INTERESTED_REPLY');
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Delivery Logs & Test
  const [testResult, setTestResult] = useState<{ success: boolean; http_status: number; response_body: string } | null>(null);
  const [logsFor, setLogsFor] = useState<WebhookEndpoint | null>(null);
  const [deliveries, setDeliveries] = useState<WebhookDeliveryLog[]>([]);
  const [loadingLogs, setLoadingLogs] = useState(false);

  useEffect(() => {
    fetchWebhooks();
  }, []);

  async function fetchWebhooks() {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (!wsId) return;
      if (wsId !== workspaceId) setWorkspaceId(wsId);
      const data = await getWebhooks(wsId);
      setWebhooks(data || []);
      setError('');
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to load webhooks');
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateWebhook() {
    if (!workspaceId) return;
    setSaving(true);
    setError('');
    try {
      const events = eventsCsv.split(',').map((s) => s.trim()).filter(Boolean);
      const created = await createWebhook({
        workspace_id: workspaceId,
        name,
        url,
        events_subscribed: events.length ? events : ['*'],
      });
      if (created.signing_secret) {
        setCreatedSecret(created.signing_secret);
      }
      await fetchWebhooks();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Error creating webhook');
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleStatus(wh: WebhookEndpoint) {
    try {
      const next = wh.status === 'ACTIVE' ? 'PAUSED' : 'ACTIVE';
      await updateWebhook(wh.id, { status: next });
      setNotice(`Webhook "${wh.name}" set to ${next}.`);
      await fetchWebhooks();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to update webhook status');
    }
  }

  async function handleTestWebhook(id: string) {
    try {
      const res = await testWebhook(id);
      setTestResult(res);
      if (logsFor?.id === id) {
        setDeliveries(await getWebhookDeliveries(id));
      }
    } catch (e: unknown) {
      setTestResult({ success: false, http_status: 400, response_body: e instanceof Error ? e.message : 'Test failed' });
    }
  }

  async function handleViewLogs(wh: WebhookEndpoint) {
    if (logsFor?.id === wh.id) {
      setLogsFor(null);
      setDeliveries([]);
      return;
    }
    setLogsFor(wh);
    setLoadingLogs(true);
    try {
      setDeliveries(await getWebhookDeliveries(wh.id));
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Could not load delivery logs');
      setDeliveries([]);
    } finally {
      setLoadingLogs(false);
    }
  }

  async function handleReplay(deliveryId: string) {
    try {
      await replayWebhookDelivery(deliveryId);
      setNotice('Webhook delivery queued for replay.');
      if (logsFor) {
        setDeliveries(await getWebhookDeliveries(logsFor.id));
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to replay delivery');
    }
  }

  async function handleDeleteWebhook(id: string) {
    try {
      await deleteWebhook(id);
      if (logsFor?.id === id) {
        setLogsFor(null);
        setDeliveries([]);
      }
      setNotice('Webhook endpoint deleted.');
      await fetchWebhooks();
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Failed to delete webhook');
    }
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Webhooks</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">Webhooks & Delivery Logs</h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              HMAC-SHA256 signed outgoing webhooks with SSRF protection, delivery history, and one-click replay.
            </p>
          </div>
          <button
            onClick={() => {
              setCreatedSecret(null);
              setShowModal(true);
            }}
            className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
          >
            + Create Webhook Endpoint
          </button>
        </div>
      </RevealAnimation>

      {error && <div className="p-3 rounded-xl bg-red-500/15 border border-red-500/30 text-red-300 font-ibm-plex-mono text-tagline-4">{error}</div>}
      {notice && <div className="p-3 rounded-xl bg-opai-green/15 border border-opai-green/30 text-opai-green font-ibm-plex-mono text-tagline-4">{notice}</div>}

      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">Webhook Subscriptions</h3>
          {loading ? (
            <div className="py-8 text-center text-white/40 font-ibm-plex-mono">Loading webhooks...</div>
          ) : webhooks.length === 0 ? (
            <div className="py-12 text-center text-white/40 font-ibm-plex-mono border border-dashed border-stroke-1/20 rounded-xl">
              No webhook endpoints configured yet.
            </div>
          ) : (
            <div className="space-y-4">
              {webhooks.map((wh) => (
                <div key={wh.id} className="p-5 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col md:flex-row md:items-center justify-between gap-4 font-ibm-plex-mono text-tagline-3">
                  <div className="space-y-1">
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-white font-inter-tight text-tagline-2">{wh.name}</span>
                      <span className={`px-2.5 py-0.5 rounded-md text-tagline-4 font-bold border ${wh.status === 'ACTIVE' ? 'bg-opai-green/15 text-opai-green border-opai-green/30' : 'bg-amber-500/15 text-amber-300 border-amber-500/30'}`}>
                        {wh.status}
                      </span>
                    </div>
                    <div className="text-opai-cyan text-tagline-4 truncate max-w-md">{wh.url}</div>
                    <div className="text-white/40 text-tagline-4">Events: {wh.events_subscribed?.join(', ') || '*'}</div>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <button onClick={() => handleViewLogs(wh)} className="px-3 py-1.5 rounded-lg bg-background-5 text-white/80 border border-stroke-1/20 text-tagline-4 font-bold cursor-pointer">
                      {logsFor?.id === wh.id ? 'Hide Logs' : 'Delivery Logs'}
                    </button>
                    <button onClick={() => handleToggleStatus(wh)} className="px-3 py-1.5 rounded-lg bg-amber-500/15 text-amber-300 border border-amber-500/30 text-tagline-4 font-bold cursor-pointer">
                      {wh.status === 'ACTIVE' ? 'Pause' : 'Resume'}
                    </button>
                    <button onClick={() => handleTestWebhook(wh.id)} className="px-3 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 text-tagline-4 font-bold cursor-pointer">
                      Test
                    </button>
                    <button onClick={() => handleDeleteWebhook(wh.id)} className="px-3 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 text-tagline-4 font-bold cursor-pointer">
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>

      {logsFor && (
        <div className="p-6 rounded-2xl bg-background-5 border border-opai-purple/30 space-y-3 font-ibm-plex-mono text-tagline-4">
          <div className="flex items-center justify-between">
            <h4 className="font-inter-tight text-tagline-2 font-bold text-white">Delivery Logs: {logsFor.name}</h4>
            <button onClick={() => setLogsFor(null)} className="text-white/50 hover:text-white cursor-pointer">Close</button>
          </div>
          {loadingLogs ? (
            <div className="py-6 text-center text-white/40">Loading delivery history...</div>
          ) : deliveries.length === 0 ? (
            <div className="py-6 text-center text-white/40">No deliveries recorded yet.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left">
                <thead className="text-white/40">
                  <tr>
                    <th className="py-2 pr-3">Status</th>
                    <th className="pr-3">Event</th>
                    <th className="pr-3">HTTP</th>
                    <th className="pr-3">Attempts</th>
                    <th className="pr-3">Error</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {deliveries.map((d) => (
                    <tr key={d.id} className="border-t border-stroke-1/10">
                      <td className={`py-2 pr-3 font-bold ${d.status === 'DELIVERED' ? 'text-opai-green' : d.status === 'FAILED' ? 'text-red-400' : 'text-amber-300'}`}>{d.status}</td>
                      <td className="pr-3 text-white">{d.event_type || 'test'}</td>
                      <td className="pr-3 text-white/70">{d.http_status ?? '—'}</td>
                      <td className="pr-3 text-white/70">{d.attempt_count}</td>
                      <td className="pr-3 text-red-300/80 max-w-xs truncate">{d.last_error || '—'}</td>
                      <td>
                        {d.event_type && (
                          <button onClick={() => handleReplay(d.id)} className="text-opai-cyan hover:underline font-bold cursor-pointer">
                            Replay
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {testResult && (
        <div className="p-4 rounded-xl bg-background-6 border border-opai-cyan/30 space-y-2 font-ibm-plex-mono text-tagline-4">
          <div className="text-opai-cyan font-bold">
            {testResult.success ? '✓ TEST WEBHOOK DISPATCHED SUCCESSFULLY' : '✗ DISPATCH TEST FAILED'}
          </div>
          <div className="text-white/80">HTTP Status: {testResult.http_status}</div>
          <div className="text-white/50 text-xs truncate">Response: {testResult.response_body}</div>
        </div>
      )}

      <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
        <h4 className="font-bold text-white text-tagline-3">HMAC-SHA256 Signature Verification Guide</h4>
        <ul className="list-disc list-inside text-white/80 space-y-1 pl-2">
          <li><code className="text-opai-purple">X-Nexsas-Signature</code>: t=timestamp,v1=sha256_hash</li>
          <li><code className="text-opai-purple">X-Nexsas-Timestamp</code>: Unix timestamp</li>
          <li><code className="text-opai-purple">X-Nexsas-Event-Id</code>: Unique Event UUID</li>
        </ul>
      </div>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-background-5 border border-stroke-1/20 p-6 space-y-4">
            <h3 className="font-inter-tight text-tagline-1 font-bold text-white">Create Webhook Endpoint</h3>
            {createdSecret ? (
              <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
                <div className="p-3 rounded-xl bg-opai-green/20 text-opai-green border border-opai-green/30">✓ Webhook endpoint created!</div>
                <div className="text-white/70">Signing Secret (save now, shown once):</div>
                <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/20 text-opai-purple font-bold break-all">{createdSecret}</div>
                <button onClick={() => setShowModal(false)} className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-bold cursor-pointer">Done</button>
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Name</label>
                  <input type="text" value={name} onChange={(e) => setName(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white" />
                </div>
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Destination URL</label>
                  <input type="text" value={url} onChange={(e) => setUrl(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3" />
                </div>
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Subscribed Events (comma-separated, * for all)</label>
                  <input type="text" value={eventsCsv} onChange={(e) => setEventsCsv(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-4" />
                </div>
                <div className="flex justify-end gap-3 pt-2">
                  <button onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 hover:text-white cursor-pointer">Cancel</button>
                  <button onClick={handleCreateWebhook} disabled={saving} className="px-5 py-2 rounded-xl bg-opai-purple text-white font-bold cursor-pointer">{saving ? 'Creating...' : 'Create Endpoint'}</button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
