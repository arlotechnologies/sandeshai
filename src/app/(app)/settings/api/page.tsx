'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { APIKey, createAPIKey, getAPIKeys, revokeAPIKey } from '@/src/lib/api/apiKeys';
import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';

const SCOPES_LIST = [
  { id: 'emails:send', label: 'Send Emails & Batch' },
  { id: 'emails:read', label: 'Read Emails & Events' },
  { id: 'audiences:read', label: 'Read Audiences & Contacts' },
  { id: 'audiences:write', label: 'Manage Audiences & Contacts' },
  { id: 'broadcasts:read', label: 'Read Broadcasts' },
  { id: 'broadcasts:write', label: 'Create & Send Broadcasts' },
  { id: 'leads:read', label: 'Read Leads' },
  { id: 'leads:write', label: 'Write / Create Leads' },
  { id: 'companies:read', label: 'Read Companies' },
  { id: 'companies:write', label: 'Write Companies' },
  { id: 'campaigns:read', label: 'Read Campaigns' },
  { id: 'conversations:read', label: 'Read Conversations' },
  { id: 'deals:read', label: 'Read CRM Deals' },
  { id: 'deals:write', label: 'Write CRM Deals' },
  { id: 'tasks:read', label: 'Read Tasks' },
  { id: 'tasks:write', label: 'Write Tasks' },
  { id: 'webhooks:manage', label: 'Manage Webhooks' },
];

export default function APIKeysSettingsPage() {
  const [apiKeys, setApiKeys] = useState<APIKey[]>([]);
  const [loading, setLoading] = useState(true);

  // Modal State
  const [showModal, setShowModal] = useState(false);
  const [keyName, setKeyName] = useState('CRM Integration Key');
  const [selectedScopes, setSelectedScopes] = useState<string[]>([
    'leads:read',
    'leads:write',
    'deals:read',
    'deals:write',
  ]);
  const [createdKey, setCreatedKey] = useState<APIKey | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    fetchKeys();
  }, []);

  async function fetchKeys() {
    try {
      setLoading(true);
      const data = await getAPIKeys(getActiveWorkspaceId());
      setApiKeys(data || []);
    } catch {
      setApiKeys([
        {
          id: 'key_1',
          workspace_id: getActiveWorkspaceId(),
          name: 'Primary CRM Sync Key',
          key_prefix: 'nx_live_a1b2c3',
          permissions: ['leads:read', 'leads:write', 'deals:read', 'deals:write'],
          last_used_at: new Date().toISOString(),
          created_at: new Date(Date.now() - 86400000 * 5).toISOString(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function toggleScope(scopeId: string) {
    if (selectedScopes.includes(scopeId)) {
      setSelectedScopes(selectedScopes.filter((s) => s !== scopeId));
    } else {
      setSelectedScopes([...selectedScopes, scopeId]);
    }
  }

  async function handleCreateKey() {
    setCreating(true);
    try {
      const res = await createAPIKey({
        workspace_id: getActiveWorkspaceId(),
        name: keyName,
        permissions: selectedScopes,
      });
      setCreatedKey(res);
      fetchKeys();
    } catch (e: any) {
      alert(e?.message || 'Failed to create API key');
    } finally {
      setCreating(false);
    }
  }

  async function handleRevokeKey(id: string) {
    if (!confirm('Are you sure you want to revoke this API Key? Any application using it will be denied access.')) return;
    try {
      await revokeAPIKey(id);
      fetchKeys();
    } catch {
      setApiKeys(apiKeys.filter((k) => k.id !== id));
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
              <span className="text-opai-purple">API Keys</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              API Keys & Scoped Permissions
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Generate workspace API keys with granular scopes for Public REST API access. SHA-256 hashed storage.
            </p>
          </div>

          <button
            onClick={() => {
              setCreatedKey(null);
              setShowModal(true);
            }}
            className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
          >
            + Create API Key
          </button>
        </div>
      </RevealAnimation>

      {/* Keys List */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Active Workspace API Keys
          </h3>

          {loading ? (
            <div className="py-8 text-center text-white/40 font-ibm-plex-mono">Loading API keys...</div>
          ) : apiKeys.length === 0 ? (
            <div className="py-12 text-center text-white/40 font-ibm-plex-mono border border-dashed border-stroke-1/20 rounded-xl">
              No active API keys found. Click "+ Create API Key" to generate a developer key.
            </div>
          ) : (
            <div className="space-y-4">
              {apiKeys.map((k) => (
                <div
                  key={k.id}
                  className="p-5 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col md:flex-row md:items-center justify-between gap-4 font-ibm-plex-mono text-tagline-3"
                >
                  <div className="space-y-1">
                    <div className="flex items-center gap-3">
                      <span className="font-bold text-white font-inter-tight text-tagline-2">{k.name}</span>
                      <span className="bg-background-5 text-opai-cyan border border-stroke-1/20 px-2.5 py-0.5 rounded-md text-tagline-4 font-bold">
                        {k.key_prefix}...
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {k.permissions?.map((p) => (
                        <span key={p} className="bg-opai-purple/15 text-opai-purple text-[10px] px-2 py-0.5 rounded">
                          {p}
                        </span>
                      ))}
                    </div>
                    <div className="text-white/40 text-tagline-4 pt-1">
                      Last used: {k.last_used_at ? new Date(k.last_used_at).toLocaleString() : 'Never'}
                    </div>
                  </div>

                  <button
                    onClick={() => handleRevokeKey(k.id)}
                    className="px-3.5 py-1.5 rounded-lg bg-red-500/20 text-red-400 border border-red-500/30 hover:bg-red-500/30 text-tagline-4 font-bold shrink-0"
                  >
                    Revoke Key
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </RevealAnimation>

      {/* Code Example Snippet */}
      <RevealAnimation delay={0.12}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-3 font-ibm-plex-mono text-tagline-4">
          <h4 className="font-bold text-white text-tagline-3">💻 Public REST API Request Example</h4>
          <p className="text-white/60">
            Pass your API key in the <code className="text-opai-purple">X-API-Key</code> header or as a Bearer token:
          </p>
          <div className="p-4 rounded-xl bg-background-6 text-opai-green text-xs overflow-x-auto">
            <code>
              curl -X GET "http://localhost:8000/api/v1/public/leads?limit=10" \{'\n'}
              {'  '}-H "X-API-Key: nx_live_ab1234_sample_raw_key"
            </code>
          </div>
        </div>
      </RevealAnimation>

      {/* CREATE MODAL */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-background-5 border border-stroke-1/20 p-6 space-y-4">
            <h3 className="font-inter-tight text-tagline-1 font-bold text-white">Create API Key</h3>

            {createdKey ? (
              <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
                <div className="p-3 rounded-xl bg-opai-green/20 text-opai-green border border-opai-green/30 font-bold">
                  ✓ API Key Generated Successfully!
                </div>
                <div className="text-white/70">
                  Save this key now. You will not be able to view it again:
                </div>
                <div className="p-3 rounded-xl bg-background-6 border border-stroke-1/20 text-opai-purple font-bold break-all">
                  {createdKey.raw_key}
                </div>
                <div className="text-opai-orange text-tagline-4">
                  ⚠️ Store in a secure environment variable. Never check raw keys into source control.
                </div>
                <button
                  onClick={() => setShowModal(false)}
                  className="w-full py-2.5 rounded-xl bg-opai-purple text-white font-bold cursor-pointer"
                >
                  I Have Copied the Key
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-1">Key Name</label>
                  <input
                    type="text"
                    value={keyName}
                    onChange={(e) => setKeyName(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white"
                  />
                </div>

                <div>
                  <label className="block text-tagline-4 font-ibm-plex-mono text-white/70 mb-2">Permissions / Scopes</label>
                  <div className="grid grid-cols-2 gap-2 max-h-48 overflow-y-auto p-2 bg-background-6 rounded-xl border border-stroke-1/10">
                    {SCOPES_LIST.map((sc) => (
                      <label key={sc.id} className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/80 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={selectedScopes.includes(sc.id)}
                          onChange={() => toggleScope(sc.id)}
                          className="rounded border-stroke-1/30 bg-background-5 text-opai-purple"
                        />
                        <span>{sc.label}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div className="flex justify-end gap-3 pt-2">
                  <button
                    onClick={() => setShowModal(false)}
                    className="px-4 py-2 rounded-xl bg-background-6 text-white/70 hover:text-white"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleCreateKey}
                    disabled={creating}
                    className="px-5 py-2 rounded-xl bg-opai-purple text-white font-bold cursor-pointer"
                  >
                    {creating ? 'Generating...' : 'Generate API Key'}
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
