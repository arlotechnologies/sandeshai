'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { AIHealth, BusinessOffering, getAIHealth, getBusinessOffering, updateBusinessOffering } from '@/src/lib/api/ai';
import { Mailbox, createMailbox, getMailboxes, sendTestEmail, testMailboxCredentials } from '@/src/lib/api/mailboxes';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';

const SETTINGS_SUBPAGES = [
  { href: '/settings/outreach', label: 'Outreach Rules' },
  { href: '/settings/members', label: 'Team & RBAC' },
  { href: '/settings/billing', label: 'Billing' },
  { href: '/settings/api', label: 'API Keys' },
  { href: '/settings/webhooks', label: 'Webhooks' },
  { href: '/settings/integrations', label: 'Integrations' },
  { href: '/settings/security', label: 'Security' },
  { href: '/settings/audit-log', label: 'Audit Log' },
  { href: '/settings/data', label: 'Data & Privacy' },
];

export default function SettingsPage() {
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');
  const [activeTab, setActiveTab] = useState<'general' | 'business' | 'ai' | 'mailboxes' | 'integrations'>('mailboxes');

  // AI & Business Offering State
  const [aiHealth, setAiHealth] = useState<AIHealth | null>(null);
  const [offering, setOffering] = useState<BusinessOffering | null>(null);
  const [savingOffering, setSavingOffering] = useState(false);

  // Mailboxes State
  const [mailboxes, setMailboxes] = useState<Mailbox[]>([]);
  const [loadingMailboxes, setLoadingMailboxes] = useState(false);

  // Connect Mailbox Wizard Modal
  const [showConnectModal, setShowConnectModal] = useState(false);
  const [wizardStep, setWizardStep] = useState<1 | 2 | 3 | 4>(1);
  const [provider, setProvider] = useState('Generic SMTP');
  const [displayName, setDisplayName] = useState('Primary Outreach');
  const [fromName, setFromName] = useState('Alex Founder');
  const [email, setEmail] = useState('alex@mycompany.com');
  const [smtpHost, setSmtpHost] = useState('smtp.mycompany.com');
  const [smtpPort, setSmtpPort] = useState(587);
  const [username, setUsername] = useState('alex@mycompany.com');
  const [password, setPassword] = useState('');
  const [smtpEncryption, setSmtpEncryption] = useState('TLS');
  const [testingConnection, setTestingConnection] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; message?: string } | null>(null);
  const [savingMailbox, setSavingMailbox] = useState(false);

  // Send Test Email Modal
  const [testMailboxId, setTestMailboxId] = useState<string | null>(null);
  const [recipientEmail, setRecipientEmail] = useState('');
  const [sendingTestMsg, setSendingTestMsg] = useState(false);
  const [testEmailFeedback, setTestEmailFeedback] = useState<string | null>(null);

  useEffect(() => {
    resolveActiveWorkspaceId().then((wsId) => {
      setWorkspaceId(wsId);
    });
  }, []);

  useEffect(() => {
    if (activeTab === 'mailboxes') {
      if (workspaceId) fetchMailboxes(workspaceId);
    } else if (activeTab === 'ai') {
      getAIHealth().then(setAiHealth).catch(() => setAiHealth(null));
    } else if (activeTab === 'business') {
      if (workspaceId) {
        getBusinessOffering(workspaceId).then(setOffering).catch(() => setOffering(null));
      }
    }
  }, [activeTab, workspaceId]);

  async function fetchMailboxes(wsId: string = workspaceId) {
    if (!wsId) return;
    try {
      setLoadingMailboxes(true);
      const data = await getMailboxes(wsId);
      setMailboxes(data || []);
    } catch {
      setMailboxes([]);
    } finally {
      setLoadingMailboxes(false);
    }
  }

  async function handleTestConnection() {
    if (!smtpHost.trim() || !username.trim() || !password) {
      setTestResult({
        success: false,
        message: 'Enter SMTP host, username, and password before testing.',
      });
      return;
    }
    setTestingConnection(true);
    setTestResult(null);
    try {
      const res = await testMailboxCredentials({
        smtp_host: smtpHost.trim(),
        smtp_port: Number(smtpPort) || 587,
        username: username.trim(),
        password,
        smtp_encryption: smtpEncryption,
      });
      setTestResult({
        success: res.success,
        message: res.message || [res.smtp_message, res.imap_message].filter(Boolean).join(' | '),
      });
    } catch (e: unknown) {
      setTestResult({
        success: false,
        message: e instanceof Error ? e.message : 'Authentication failed. Check your username and app password.',
      });
    } finally {
      setTestingConnection(false);
    }
  }

  async function handleSaveMailbox() {
    if (!workspaceId) {
      toast.error('Workspace not loaded', 'Please reload the page.');
      return;
    }
    if (!password) {
      toast.error('Password required', 'Enter an SMTP app password before saving.');
      return;
    }
    setSavingMailbox(true);
    try {
      await createMailbox({
        workspace_id: workspaceId,
        display_name: displayName,
        from_name: fromName,
        email: email,
        provider: provider,
        smtp_host: smtpHost,
        smtp_port: Number(smtpPort),
        username: username,
        password: password,
        smtp_encryption: smtpEncryption,
        daily_limit: 100,
      });
      setShowConnectModal(false);
      setPassword('');
      toast.success('Mailbox connected');
      fetchMailboxes(workspaceId);
    } catch (e: unknown) {
      toast.error('Failed to save mailbox', e instanceof Error ? e.message : 'Error');
    } finally {
      setSavingMailbox(false);
    }
  }

  async function handleSendTestMessage() {
    if (!testMailboxId || !recipientEmail) return;
    setSendingTestMsg(true);
    setTestEmailFeedback(null);
    try {
      const res = await sendTestEmail(testMailboxId, recipientEmail);
      setTestEmailFeedback(res.message);
    } catch (e: any) {
      setTestEmailFeedback(e?.message || 'Failed to send test email message.');
    } finally {
      setSendingTestMsg(false);
    }
  }

  return (
    <div className="space-y-8">
      {/* Header */}
      <RevealAnimation>
        <div>
          <h1 className="font-inter-tight text-heading-3 md:text-heading-2 font-bold text-white">
            Workspace Settings
          </h1>
          <p className="font-inter-tight text-tagline-2 text-white/50 mt-1">
            Manage mailboxes, AI engine capabilities, business offering profile & security.
          </p>
        </div>
      </RevealAnimation>

      {/* Settings Sub-Pages Quick Links */}
      <div className="flex flex-wrap gap-2">
        {SETTINGS_SUBPAGES.map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="px-3 py-1.5 rounded-lg bg-background-5 border border-stroke-1/10 hover:border-opai-purple/40 text-tagline-4 font-ibm-plex-mono text-white/70 hover:text-white transition-colors"
          >
            {item.label} →
          </Link>
        ))}
      </div>

      {/* Settings Navigation Tabs */}
      <RevealAnimation delay={0.1}>
        <div className="flex items-center gap-2 border-b border-stroke-1/10 pb-4 overflow-x-auto">
          {[
            { id: 'mailboxes', label: 'Mailboxes' },
            { id: 'business', label: 'Business Offering' },
            { id: 'ai', label: 'AI Engine & Models' },
            { id: 'general', label: 'General' },
            { id: 'integrations', label: 'Integrations' },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setActiveTab(tab.id as any)}
              className={`px-4 py-2 rounded-xl font-ibm-plex-mono text-tagline-3 font-medium transition-all cursor-pointer whitespace-nowrap ${
                activeTab === tab.id
                  ? 'bg-opai-purple text-white shadow-lg shadow-opai-purple/20'
                  : 'bg-background-5 text-white/60 hover:text-white hover:bg-background-6'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </RevealAnimation>

      {/* Tab Panels */}
      <RevealAnimation delay={0.2}>
        <div className="space-y-6">
          {activeTab === 'mailboxes' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-6">
              <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
                <div>
                  <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Mailboxes</h3>
                  <p className="font-inter-tight text-tagline-4 text-white/50">
                    Connect the email accounts you want to use for outreach. Encrypted with server-side Fernet security.
                  </p>
                </div>
                <button
                  onClick={() => {
                    setWizardStep(1);
                    setTestResult(null);
                    setShowConnectModal(true);
                  }}
                  className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 transition-opacity cursor-pointer flex items-center justify-center gap-2"
                >
                  <span>+</span> Connect Mailbox
                </button>
              </div>

              {/* Mailbox List */}
              {loadingMailboxes ? (
                <div className="py-12 text-center text-white/40 font-ibm-plex-mono">Loading connected mailboxes...</div>
              ) : mailboxes.length === 0 ? (
                <div className="py-16 text-center border border-dashed border-stroke-1/20 rounded-xl space-y-3">
                  <p className="font-inter-tight text-tagline-2 text-white/70">No mailboxes connected yet.</p>
                  <p className="font-inter-tight text-tagline-4 text-white/40 max-w-md mx-auto">
                    Connect an SMTP mailbox to enable cold email campaigns, automated follow-ups, and lead engagement.
                  </p>
                </div>
              ) : (
                <div className="grid grid-cols-1 gap-4">
                  {mailboxes.map((mb) => (
                    <div
                      key={mb.id}
                      className="p-5 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col md:flex-row md:items-center justify-between gap-4"
                    >
                      <div className="space-y-1">
                        <div className="flex items-center gap-3">
                          <span className="font-inter-tight text-tagline-2 font-bold text-white">{mb.display_name}</span>
                          {mb.is_default && (
                            <span className="font-ibm-plex-mono text-tagline-4 bg-opai-purple/20 text-opai-purple border border-opai-purple/30 px-2.5 py-0.5 rounded-md">
                              DEFAULT
                            </span>
                          )}
                          <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-md">
                            {mb.status || 'CONNECTED'}
                          </span>
                        </div>
                        <p className="font-ibm-plex-mono text-tagline-3 text-white/70">
                          {mb.from_name} &lt;{mb.email}&gt;
                        </p>
                        <div className="flex items-center gap-4 text-tagline-4 text-white/40 font-inter-tight pt-1">
                          <span>Provider: {mb.provider || 'SMTP'}</span>
                          <span>Daily Limit: {mb.daily_limit}</span>
                          <span>Sent Today: {mb.sent_today}</span>
                        </div>
                      </div>

                      <div className="flex items-center gap-2">
                        <button
                          onClick={() => {
                            setTestMailboxId(mb.id);
                            setRecipientEmail('');
                            setTestEmailFeedback(null);
                          }}
                          className="px-4 py-2 rounded-xl bg-background-5 border border-stroke-1/20 text-white font-ibm-plex-mono text-tagline-4 hover:border-opai-purple/40 transition-colors cursor-pointer"
                        >
                          Send Test Email
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {activeTab === 'business' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-6">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Business Offering Profile</h3>
              <p className="font-inter-tight text-tagline-3 text-white/50">
                Ground AI personalization hooks & email drafts with your specific value propositions.
              </p>
              <div className="space-y-4">
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Company / Product Name</label>
                  <input
                    type="text"
                    value={offering?.name || ''}
                    onChange={(e) => setOffering((prev: any) => ({ ...prev, name: e.target.value }))}
                    className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white font-inter-tight"
                  />
                </div>
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Value Proposition</label>
                  <textarea
                    rows={3}
                    value={offering?.value_proposition || ''}
                    onChange={(e) => setOffering((prev: any) => ({ ...prev, value_proposition: e.target.value }))}
                    className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white font-inter-tight"
                  />
                </div>
                <button
                  onClick={async () => {
                    setSavingOffering(true);
                    try {
                      await updateBusinessOffering({ workspace_id: workspaceId, name: offering?.name || 'Company', value_proposition: offering?.value_proposition });
                      alert('Saved Business Offering Profile!');
                    } finally {
                      setSavingOffering(false);
                    }
                  }}
                  className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
                >
                  {savingOffering ? 'Saving...' : 'Save Offering Profile'}
                </button>
              </div>
            </div>
          )}

          {activeTab === 'ai' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-6">
              <div className="flex items-center justify-between border-b border-stroke-1/10 pb-4">
                <div>
                  <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">AI Provider Infrastructure</h3>
                  <p className="font-inter-tight text-tagline-4 text-white/50">Groq Cloud AI Inference Engine</p>
                </div>
                <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/15 text-opai-green border border-opai-green/30 px-3 py-1 rounded-lg">
                  {aiHealth?.status || 'UNKNOWN'}
                </span>
              </div>
              {aiHealth && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 font-ibm-plex-mono text-tagline-4">
                  <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10">
                    <span className="text-white/40 block">Provider</span>
                    <span className="text-white font-semibold">{aiHealth.provider}</span>
                  </div>
                  <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10">
                    <span className="text-white/40 block">Configured Model</span>
                    <span className="text-white font-semibold">{aiHealth.configured_model}</span>
                  </div>
                </div>
              )}
            </div>
          )}

          {activeTab === 'general' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Workspace Overview</h3>
              <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 font-ibm-plex-mono text-tagline-4 space-y-1">
                <div className="text-white/50">Active Workspace ID</div>
                <div className="text-white break-all">{workspaceId || 'Not loaded'}</div>
              </div>
              <div className="flex flex-wrap gap-3 pt-2">
                <Link href="/settings/outreach" className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-xs">
                  Configure Outreach Rules →
                </Link>
                <Link href="/settings/security" className="px-4 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white font-ibm-plex-mono text-xs">
                  Security & Password →
                </Link>
              </div>
            </div>
          )}

          {activeTab === 'integrations' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Integrations & APIs</h3>
              <p className="font-inter-tight text-tagline-4 text-white/60">
                Manage connected services, n8n workflows, outgoing HMAC webhooks, and scoped REST API keys.
              </p>
              <div className="flex flex-wrap gap-3">
                <Link href="/settings/integrations" className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-xs">
                  Open Integration Health →
                </Link>
                <Link href="/settings/api" className="px-4 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white font-ibm-plex-mono text-xs">
                  Manage API Keys →
                </Link>
                <Link href="/settings/webhooks" className="px-4 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white font-ibm-plex-mono text-xs">
                  Manage Webhooks →
                </Link>
              </div>
            </div>
          )}
        </div>
      </RevealAnimation>

      {/* Connect Mailbox Multi-Step Modal */}
      {showConnectModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-xl rounded-2xl border border-stroke-1/10 bg-background-5 p-6 md:p-8 space-y-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-4">
              <div>
                <h3 className="font-inter-tight text-heading-4 font-bold text-white">Connect Mailbox Wizard</h3>
                <p className="font-ibm-plex-mono text-tagline-4 text-white/50">Step {wizardStep} of 4</p>
              </div>
              <button onClick={() => setShowConnectModal(false)} className="text-white/40 hover:text-white text-xl cursor-pointer">×</button>
            </div>

            {/* Step 1: Provider */}
            {wizardStep === 1 && (
              <div className="space-y-4">
                <label className="block font-inter-tight text-tagline-2 font-semibold text-white">Select Mailbox Provider</label>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {['Generic SMTP', 'Gmail / Google Workspace', 'Outlook / Microsoft 365', 'Custom Domain SMTP'].map((p) => (
                    <button
                      key={p}
                      onClick={() => setProvider(p)}
                      className={`p-4 rounded-xl border text-left font-inter-tight transition-all cursor-pointer ${
                        provider === p ? 'border-opai-purple bg-opai-purple/10 text-white' : 'border-stroke-1/10 bg-background-6 text-white/70 hover:border-white/30'
                      }`}
                    >
                      <span className="font-semibold block">{p}</span>
                    </button>
                  ))}
                </div>
                <div className="flex justify-end pt-4">
                  <button onClick={() => setWizardStep(2)} className="px-5 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 cursor-pointer">
                    Next: Sender Info →
                  </button>
                </div>
              </div>
            )}

            {/* Step 2: Sender */}
            {wizardStep === 2 && (
              <div className="space-y-4">
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Display Name (Label)</label>
                  <input
                    type="text"
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                  />
                </div>
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">From Name</label>
                  <input
                    type="text"
                    value={fromName}
                    onChange={(e) => setFromName(e.target.value)}
                    className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                  />
                </div>
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-3 text-white/70 mb-1">Email Address</label>
                  <input
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
                  />
                </div>
                <div className="flex justify-between pt-4">
                  <button onClick={() => setWizardStep(1)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">
                    ? Back
                  </button>
                  <button onClick={() => setWizardStep(3)} className="px-5 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono">
                    Next: SMTP Config ?
                  </button>
                </div>
              </div>
            )}

            {/* Step 3: SMTP Config */}
            {wizardStep === 3 && (
              <div className="space-y-4">
                <div className="grid grid-cols-3 gap-3">
                  <div className="col-span-2">
                    <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">SMTP Host</label>
                    <input type="text" value={smtpHost} onChange={(e) => setSmtpHost(e.target.value)} className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-3 py-2 text-white" />
                  </div>
                  <div>
                    <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Port</label>
                    <input type="number" value={smtpPort} onChange={(e) => setSmtpPort(Number(e.target.value))} className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-3 py-2 text-white" />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Encryption</label>
                    <select value={smtpEncryption} onChange={(e) => setSmtpEncryption(e.target.value)} className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-3 py-2 text-white">
                      <option value="TLS">TLS</option>
                      <option value="SSL">SSL</option>
                      <option value="NONE">None</option>
                    </select>
                  </div>
                  <div>
                    <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">SMTP Username</label>
                    <input type="text" value={username} onChange={(e) => setUsername(e.target.value)} className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-3 py-2 text-white" />
                  </div>
                </div>
                <div>
                  <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">App Password (Encrypted with Fernet)</label>
                  <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter SMTP app password" className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-3 py-2 text-white" />
                </div>
                <div className="flex justify-between pt-4">
                  <button onClick={() => setWizardStep(2)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono cursor-pointer">
                    ← Back
                  </button>
                  <button onClick={() => setWizardStep(4)} className="px-5 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono cursor-pointer">
                    Next: Test Connection →
                  </button>
                </div>
              </div>
            )}

            {/* Step 4: Test Connection */}
            {wizardStep === 4 && (
              <div className="space-y-4 text-center py-4">
                <p className="font-inter-tight text-tagline-2 text-white">Test authenticated SMTP connection before saving.</p>

                {testResult && (
                  <div className={`p-4 rounded-xl text-left border ${testResult.success ? 'bg-opai-green/10 border-opai-green/30 text-opai-green' : 'bg-red-500/10 border-red-500/30 text-red-400'}`}>
                    <p className="font-bold">{testResult.success ? '✓ Success' : '✗ Connection Error'}</p>
                    <p className="text-sm font-ibm-plex-mono mt-1">{testResult.message}</p>
                  </div>
                )}

                <div className="flex justify-center gap-3 pt-4">
                  <button onClick={handleTestConnection} disabled={testingConnection} className="px-5 py-2.5 rounded-xl bg-background-6 border border-stroke-1/20 text-white font-ibm-plex-mono cursor-pointer">
                    {testingConnection ? 'Testing SMTP...' : 'Test Connection'}
                  </button>

                  <button onClick={handleSaveMailbox} disabled={savingMailbox} className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold cursor-pointer">
                    {savingMailbox ? 'Saving...' : 'Save Mailbox'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Send Test Email Modal */}
      {testMailboxId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
          <div className="w-full max-w-md rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
            <h3 className="font-inter-tight text-heading-4 font-bold text-white">Send Real Test Email</h3>
            <p className="font-inter-tight text-tagline-4 text-white/60">Enter recipient address to verify outreach delivery.</p>
            <input
              type="email"
              value={recipientEmail}
              onChange={(e) => setRecipientEmail(e.target.value)}
              placeholder="you@company.com"
              className="w-full bg-background-6 border border-stroke-1/10 rounded-xl px-4 py-2.5 text-white"
            />
            {testEmailFeedback && <p className="font-ibm-plex-mono text-tagline-4 text-opai-green">{testEmailFeedback}</p>}
            <div className="flex justify-end gap-2 pt-2">
              <button onClick={() => setTestMailboxId(null)} className="px-4 py-2 rounded-xl bg-background-6 text-white/70 font-ibm-plex-mono">Cancel</button>
              <button onClick={handleSendTestMessage} disabled={sendingTestMsg} className="px-5 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-semibold">
                {sendingTestMsg ? 'Sending...' : 'Send Test'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
