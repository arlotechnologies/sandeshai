'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { OutreachSettings, emergencyPauseOutreach, emergencyResumeOutreach, getOutreachSettings, updateOutreachSettings } from '@/src/lib/api/outreach';

import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function OutreachSettingsPage() {
  const [settings, setSettings] = useState<OutreachSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [togglingPause, setTogglingPause] = useState(false);

  useEffect(() => {
    let isMounted = true;
    async function fetchSettings() {
      setLoading(true);
      try {
        const data = await getOutreachSettings(getActiveWorkspaceId());
        if (isMounted) setSettings(data);
      } catch {
        if (isMounted) {
          setSettings({
            id: '1',
            workspace_id: getActiveWorkspaceId(),
            sender_name: 'Growth Outreach Team',
            business_address: '100 Technology Way, San Francisco, CA',
            default_signature: 'Best regards,\nGrowth Outreach Team',
            unsubscribe_text: 'If you prefer not to receive future emails, click here to unsubscribe.',
            emergency_paused: false,
          });
        }
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    fetchSettings();
    return () => {
      isMounted = false;
    };
  }, []);

  async function handleSave() {
    if (!settings) return;
    setSaving(true);
    try {
      await updateOutreachSettings(settings);
      alert('Outreach settings saved!');
    } catch (e: any) {
      alert(e?.message || 'Failed to save settings');
    } finally {
      setSaving(false);
    }
  }

  async function handleToggleEmergencyPause() {
    if (!settings) return;
    setTogglingPause(true);
    try {
      if (settings.emergency_paused) {
        const res = await emergencyResumeOutreach(getActiveWorkspaceId());
        setSettings((prev) => prev ? { ...prev, emergency_paused: res.emergency_paused } : null);
      } else {
        const res = await emergencyPauseOutreach(getActiveWorkspaceId());
        setSettings((prev) => prev ? { ...prev, emergency_paused: res.emergency_paused } : null);
      }
    } catch (e: any) {
      alert(e?.message || 'Action failed');
    } finally {
      setTogglingPause(false);
    }
  }

  return (
    <div className="space-y-8 max-w-4xl">
      {/* Header */}
      <RevealAnimation>
        <div>
          <h1 className="font-inter-tight text-heading-3 md:text-heading-2 font-bold text-white">
            Outreach & Safety Settings
          </h1>
          <p className="font-inter-tight text-tagline-2 text-white/50 mt-1">
            Configure default email footer, compliance unsubscribe text, and workspace emergency killswitch.
          </p>
        </div>
      </RevealAnimation>

      {/* Emergency Killswitch Banner */}
      <RevealAnimation delay={0.1}>
        <div
          className={`p-6 rounded-2xl border flex flex-col sm:flex-row sm:items-center justify-between gap-4 transition-all ${
            settings?.emergency_paused
              ? 'bg-red-500/15 border-red-500/40 text-red-300'
              : 'bg-background-5 border-stroke-1/10 text-white'
          }`}
        >
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xl">{settings?.emergency_paused ? '🛑' : '🛡️'}</span>
              <h3 className="font-inter-tight text-tagline-1 font-bold">
                {settings?.emergency_paused ? 'EMERGENCY OUTREACH PAUSED' : 'Workspace Outreach Active'}
              </h3>
            </div>
            <p className="font-inter-tight text-tagline-4 text-white/60">
              {settings?.emergency_paused
                ? 'No campaign emails will be queued or sent for this workspace until resumed.'
                : 'Emergency killswitch will immediately freeze all outgoing campaign email queues across the entire workspace.'}
            </p>
          </div>

          <button
            onClick={handleToggleEmergencyPause}
            disabled={togglingPause}
            className={`px-5 py-2.5 rounded-xl font-ibm-plex-mono text-tagline-3 font-semibold transition-all cursor-pointer whitespace-nowrap ${
              settings?.emergency_paused
                ? 'bg-opai-green text-black hover:opacity-90'
                : 'bg-red-500 text-white hover:bg-red-600'
            }`}
          >
            {togglingPause
              ? 'Processing...'
              : settings?.emergency_paused
              ? '▶ Resume All Outreach'
              : '🛑 Pause All Outreach'}
          </button>
        </div>
      </RevealAnimation>

      {/* Footer & Signature Configuration */}
      <RevealAnimation delay={0.2}>
        <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-6">
          <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Default Footer & Unsubscribe Config</h3>

          {loading ? (
            <div className="py-8 text-center text-white/40 font-ibm-plex-mono">Loading settings...</div>
          ) : (
            <div className="space-y-4">
              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Sender / Business Name</label>
                <input
                  type="text"
                  value={settings?.sender_name || ''}
                  onChange={(e) => setSettings((prev) => prev ? { ...prev, sender_name: e.target.value } : null)}
                  className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Physical Business Address</label>
                <input
                  type="text"
                  value={settings?.business_address || ''}
                  onChange={(e) => setSettings((prev) => prev ? { ...prev, business_address: e.target.value } : null)}
                  className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Default Email Signature</label>
                <textarea
                  rows={3}
                  value={settings?.default_signature || ''}
                  onChange={(e) => setSettings((prev) => prev ? { ...prev, default_signature: e.target.value } : null)}
                  className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white font-mono"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Mandatory Unsubscribe Text</label>
                <input
                  type="text"
                  value={settings?.unsubscribe_text || ''}
                  onChange={(e) => setSettings((prev) => prev ? { ...prev, unsubscribe_text: e.target.value } : null)}
                  className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                />
              </div>

              <div className="pt-2 flex justify-end">
                <button
                  onClick={handleSave}
                  disabled={saving}
                  className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold hover:opacity-90 transition-opacity cursor-pointer"
                >
                  {saving ? 'Saving Settings...' : 'Save Settings'}
                </button>
              </div>
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
