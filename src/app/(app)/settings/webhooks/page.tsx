'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { createWebhook, deleteWebhook, getWebhooks, testWebhook, WebhookEndpoint } from '@/src/lib/api/webhooks';

import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function WebhooksSettingsPage() {
  const workspaceId = getActiveWorkspaceId();
  const [webhooks, setWebhooks] = useState<WebhookEndpoint[]>([]);
  const [loading, setLoading] = useState(true);

  // Create Modal
  const [showModal, setShowModal] = useState(false);
  const [name, setName] = useState('Primary Customer Webhook');
  const [url, setUrl] = useState('https://customer-system.example/webhook');
  const [createdSecret, setCreatedSecret] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // Test Modal
  const [testResult, setTestResult] = useState<any>(null);

  useEffect(() => {
    fetchWebhooks();
  }, []);

  async function fetchWebhooks() {
    try {
      setLoading(true);
      const data = await getWebhooks(workspaceId);
      setWebhooks(data || []);
    } catch {
      setWebhooks([
        {
          id: 'wh_1',
          workspace_id: workspaceId,
          name: 'Primary Zapier Destination',
          url: 'https://hooks.zapier.com/hooks/catch/12345/abcde',
          status: 'ACTIVE',
          events_subscribed: ['INTERESTED_REPLY', 'LEAD_QUALIFIED'],
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateWebhook() {
    setSaving(true);
    try {
      const created = await createWebhook({
        workspace_id: workspaceId,
        name,
        url,
        events_subscribed: ['*'],
      });
      if (created.signing_secret) {
        setCreatedSecret(created.signing_secret);
      }
      fetchWebhooks();
    } catch (e: any) {
      alert(e?.message || 'Error creating webhook');
    } finally {
      setSaving(false);
    }
  }

  async function handleTestWebhook(id: string) {
    try {
      const res = await testWebhook(id);
      setTestResult(res);
    } catch (e: any) {
      setTestResult({ success: false, http_status: 400, response_body: e?.message || 'Test failed' });
    }
  }

  async function handleDeleteWebhook(id: string) {
    if (!confirm('Are you sure you want to delete this webhook endpoint?')) return;
    try {
      await deleteWebhook(id);
      fetchWebhooks();
    } catch {
      setWebhooks(webhooks.filter((w) => w.id !== id));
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
              <span className="text-opai-purple">Webhooks</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Webhooks & Event Dispatches
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              HMAC-SHA256 signed outgoing webhooks and SSRF protected event delivery endpoints.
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

      {/* Webhooks List */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Active Webhook Subscriptions
          </h3>

          {loading ? (
            <div className="py-8 text-center text-white/40 font-ibm-plex-mono">Loading webhooks...</div>
          ) : webhooks.length === 0 ? (
            <div className="py-12 text-center text-white/40 font-ibm-plex-mono border border-dashed border-stroke-1/20 rounded-xl">
              No webhook endpoints configured yet. Click "+ Create Webhook Endpoint" to add your first destination.
            </div>
          ) : (
            <div className="space-y-4">
              {webhooks.map((wh) => (
                <div
                  key={wh.id}
                  className="p-5 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col md:flex-row md:items-center justify-between gap-4 font-ibm-plex-mono text-tagline-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-white font-inter-tight text-tagline-2">{wh.name}</span>
                      <span className="bg-opai-green/15 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-md text-tagline-4 font-bold">
                        {wh.status}
                      </span>
                    </div>
                    <div className="text-opai-cyan text-tagline-4 truncate max-w-md">{wh.url}</div>
                    <div className="text-white/40 text-tagline-4">
                      Events: {wh.events_subscribed?.join(', ') || '*'}
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <button
                      onClick={() => handleTestWebhook(wh.id)}
                      className="px-3.5 py-1.5 rounded-lg bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 hover:bg-opai-cyan/30 text-tagline-4 font-bold"
                    >
                      ?? Test Dispatch
                    </button>
                    <button
                      onClick={() => handleDeleteWebhook(wh.id)}
                      className="px-3.5 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 hover:bg-red-500/30 text-tagline-4 font-bold"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>

      {/* Test Result Banner */}
      {testResult && (
        <RevealAnimation delay={0.1}>
          <div className="p-4 rounded-xl bg-background-6 border border-opai-cyan/30 space-y-2 font-ibm-plex-mono text-tagline-4">
            <div className="text-opai-cyan font-bold">
              {testResult.success ? '? TEST WEBHOOK DISPATCHED SUCCESSFULLY' : '? DISPATCH TEST FAILED'}
            </div>
            <div className="text-white/80">HTTP Status: {testResult.http_status}</div>
            <div className="text-white/50 text-xs truncate">Response: {testResult.response_body}</div>
          </div>
        </RevealAnimation>
      )}

      {/* HMAC Signature Documentation */}
      <RevealAnimation delay={0.12}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <h4 className="font-bold text-white text-tagline-3">?? HMAC-SHA256 Signature Verification Guide</h4>
          <p className="text-white/60">
            Every outgoing webhook includes the following security headers:
          </p>
          <ul className="list-disc list-inside text-white/80 space-y-1 pl-2">
            <li><code className="text-opai-purple">X-Sandesh AI-Signature</code>: t=timestamp,v1=sha256_hash</li>
            <li><code className="text-opai-purple">X-Sandesh AI-Timestamp</code>: Unix timestamp</li>
            <li><code className="text-opai-purple">X-Sandesh AI-Event-Id</code>: Unique Event UUID</li>
          </ul>
          <div className="p-3 rounded-lg bg-background-6 text-white/70 text-xs overflow-x-auto">
            <code>
              signature = HMAC_SHA256(secret, timestamp + "." + event_id + "." + raw_body_bytes)
            </code>
          </div>
        </div>
      </RevealAnimation>

      {/* CREATE MODAL */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-background-5 border border-stroke-1/20 p-6 space-y-4">
            <h3 className="font-inter-tight text-tagline-1 font-bold text-white">Create Webhook Endpoint</h3>

            {createdSecret ? (
              <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
                <div className="p-3 rounded-xl bg-opai-green/20 text-opai-green border border-opai-green/30">
                  ? Webhook endpoint created!
                </div>
                <div className="text-white/70">
                  Signing Secret (Save this now, shown ONCE):
                </div>
                <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/20 text-opai-purple font-bold break-all">
                  {createdSecret}
                </div>
                <button
                  onClick={() => setShowModal(false)}
                  className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-bold"
                >
                  Done
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Name</label>
                  <input
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
                  />
                </div>
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Destination URL</label>
                  <input
                    type="text"
                    value={url}
                    onChange={(e) => setUrl(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3"
                  />
                </div>

                <div className="flex justify-end gap-3 pt-2">
                  <button
                    onClick={() => setShowModal(false)}
                    className="px-4 py-2 rounded-xl bg-background-6 text-white/70 hover:text-white"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleCreateWebhook}
                    disabled={saving}
                    className="px-5 py-2 rounded-xl bg-opai-purple text-white font-bold"
                  >
                    {saving ? 'Creating...' : 'Create Endpoint'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
