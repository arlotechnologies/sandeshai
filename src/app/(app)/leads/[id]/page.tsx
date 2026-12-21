'use client';

import { use, useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import {
  getLead,
  Lead,
  getLeadNotes,
  LeadNote,
  createLeadNote,
  getLeadActivities,
  LeadActivity,
  analyzeLead,
  EmailDraftResult,
  generateEmailDraft,
  getLeadIntelligence,
  LeadIntelligence,
  personalizeLead,
  PersonalizationResult,
} from '@/src/lib/api/leads';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import {
  SparklesIcon,
  UserIcon,
  MailIcon,
  BuildingIcon,
  RefreshCwIcon,
  PlusIcon,
} from '@/src/components/shared/icons/untitled-icons';

export default function LeadDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const leadId = resolvedParams.id;
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');

  const [lead, setLead] = useState<Lead | null>(null);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'timeline' | 'ai_intel' | 'notes'>('overview');

  // Notes & Activities
  const [notes, setNotes] = useState<LeadNote[]>([]);
  const [newNoteContent, setNewNoteContent] = useState('');
  const [savingNote, setSavingNote] = useState(false);
  const [activities, setActivities] = useState<LeadActivity[]>([]);

  // AI Intelligence State
  const [intel, setIntel] = useState<LeadIntelligence | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [pers, setPers] = useState<PersonalizationResult | null>(null);
  const [personalizing, setPersonalizing] = useState(false);

  // Email Draft Modal State
  const [showEmailModal, setShowEmailModal] = useState(false);
  const [draftTone, setDraftTone] = useState('Professional');
  const [emailDraft, setEmailDraft] = useState<EmailDraftResult | null>(null);
  const [generatingDraft, setGeneratingDraft] = useState(false);

  const loadLeadData = async () => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) {
        setLead(null);
        return;
      }
      const leadData = await getLead(leadId, wsId);
      setLead(leadData);

      // Load related data asynchronously
      Promise.all([
        getLeadIntelligence(wsId, leadId).catch(() => null),
        getLeadNotes(leadId, wsId).catch(() => []),
        getLeadActivities(leadId, wsId).catch(() => []),
      ]).then(([intelData, notesData, activitiesData]) => {
        setIntel(intelData);
        setNotes(notesData || []);
        setActivities(activitiesData || []);
      });
    } catch (err) {
      console.error('Error loading lead:', err);
      setLead(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadLeadData();
  }, [leadId]);

  async function handleRunAnalysis() {
    if (!workspaceId) return;
    setAnalyzing(true);
    try {
      const data = await analyzeLead(workspaceId, leadId);
      setIntel(data);
      toast.success('Analysis complete', 'Lead score and signals updated.');
    } catch (e: unknown) {
      toast.error('Analysis failed', e instanceof Error ? e.message : 'Error occurred');
    } finally {
      setAnalyzing(false);
    }
  }

  async function handleGeneratePersonalization() {
    if (!workspaceId) return;
    setPersonalizing(true);
    try {
      const res = await personalizeLead(workspaceId, leadId);
      setPers(res);
      toast.success('Personalization ready', 'Talking points generated.');
    } catch (e: unknown) {
      toast.error('Personalization failed', e instanceof Error ? e.message : 'Error occurred');
    } finally {
      setPersonalizing(false);
    }
  }

  async function handleGenerateEmailDraft(toneOverride?: string) {
    if (!lead || !workspaceId) return;
    setGeneratingDraft(true);
    try {
      const draft = await generateEmailDraft(workspaceId, leadId, { tone: toneOverride || draftTone });
      setEmailDraft(draft);
    } catch (e: unknown) {
      toast.error('Draft generation failed', e instanceof Error ? e.message : 'Please ensure AI engine is configured.');
    } finally {
      setGeneratingDraft(false);
    }
  }

  async function handleAddNote(e: React.FormEvent) {
    e.preventDefault();
    if (!newNoteContent.trim() || !workspaceId) return;
    try {
      setSavingNote(true);
      const note = await createLeadNote(leadId, newNoteContent.trim(), workspaceId);
      setNotes((prev) => [note, ...prev]);
      setNewNoteContent('');
      toast.success('Note saved');
    } catch (err: unknown) {
      toast.error('Failed to save note', err instanceof Error ? err.message : String(err));
    } finally {
      setSavingNote(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <div className="h-6 w-32 bg-white/10 rounded-lg animate-pulse" />
        <CardSkeleton />
        <CardSkeleton />
      </div>
    );
  }

  if (!lead) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <Link
          href="/leads"
          className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
        >
          ← Back to Leads
        </Link>
        <EmptyState
          icon="👤"
          title="Prospect Not Found"
          description="The requested prospect record could not be found in your active workspace."
          action={{ label: 'Return to Leads Directory', href: '/leads' }}
        />
      </div>
    );
  }

  const score = intel?.final_score ?? (lead.metadata_json?.ai_score as number) ?? 50;
  const leadName = lead.full_name || `${lead.first_name || ''} ${lead.last_name || ''}`.trim() || lead.email || 'Unnamed Prospect';
  const companyName = lead.company?.name || lead.company_name || 'No Company';

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Back Link */}
      <Link
        href="/leads"
        className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
      >
        ← Back to Leads
      </Link>

      {/* Header Profile Card */}
      <RevealAnimation delay={0.05} instant>
        <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-center gap-5">
            <div className="size-16 rounded-2xl bg-linear-to-tr from-opai-purple/40 to-opai-cyan/40 border border-stroke-1/20 flex items-center justify-center font-bold text-2xl text-white shrink-0 shadow-lg font-instrument-serif">
              {leadName[0].toUpperCase()}
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-3">
                <h2 className="font-instrument-serif text-3xl text-white font-normal">{leadName}</h2>
                <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/20 text-opai-green border border-opai-green/30 px-3 py-1 rounded-full font-bold">
                  ⚡ Fit Score: {score}/100
                </span>
                <span className="font-ibm-plex-mono text-tagline-4 bg-white/10 text-white/70 px-2.5 py-0.5 rounded-full uppercase">
                  {lead.status}
                </span>
              </div>
              <p className="font-inter-tight text-tagline-2 text-white/70">
                {lead.job_title || 'Prospect'} at <span className="text-white font-medium">{companyName}</span>
              </p>
              <div className="flex flex-wrap items-center gap-4 font-ibm-plex-mono text-tagline-4 text-white/40 pt-1">
                {lead.location && <span>📍 {lead.location}</span>}
                {lead.email && <span>📧 {lead.email}</span>}
                {lead.phone && <span>📞 {lead.phone}</span>}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <button
              type="button"
              disabled={analyzing}
              onClick={handleRunAnalysis}
              className="px-4 py-2.5 rounded-xl border border-opai-purple/40 bg-background-4 font-ibm-plex-mono text-tagline-3 text-opai-purple hover:bg-opai-purple/10 transition-colors cursor-pointer disabled:opacity-50"
            >
              {analyzing ? 'Scoring...' : 'Analyze Lead'}
            </button>
            <button
              type="button"
              onClick={() => {
                setShowEmailModal(true);
                handleGenerateEmailDraft();
              }}
              className="px-5 py-2.5 rounded-xl bg-linear-to-r from-opai-purple to-opai-cyan text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 transition-opacity cursor-pointer flex items-center gap-2"
            >
              <SparklesIcon className="size-4 text-white" />
              <span>Generate Email Draft</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Tabs Nav */}
      <div className="flex border-b border-stroke-1/10 gap-6">
        {(['overview', 'ai_intel', 'notes', 'timeline'] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActiveTab(tab)}
            className={`pb-3 font-ibm-plex-mono text-tagline-3 capitalize transition-colors cursor-pointer ${
              activeTab === tab
                ? 'text-opai-purple border-b-2 border-opai-purple font-medium'
                : 'text-white/50 hover:text-white'
            }`}
          >
            {tab === 'ai_intel' ? 'AI Intelligence' : tab}
          </button>
        ))}
      </div>

      {/* Tab Content */}
      <RevealAnimation delay={0.1} instant>
        <div>
          {activeTab === 'overview' && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="md:col-span-2 space-y-6">
                {/* AI Intelligence Summary Banner */}
                {intel && (
                  <div className="rounded-2xl border border-opai-purple/30 bg-background-5 p-6 space-y-4">
                    <div className="flex items-center justify-between">
                      <h3 className="font-inter-tight text-tagline-1 font-semibold text-white flex items-center gap-2">
                        <SparklesIcon className="size-4 text-opai-cyan" />
                        <span>Qualification & Fit Breakdown</span>
                      </h3>
                      <span className="font-ibm-plex-mono text-tagline-4 bg-opai-purple/20 text-opai-purple px-2.5 py-0.5 rounded">
                        Model: {intel.model || 'Groq Llama 3.3'}
                      </span>
                    </div>

                    <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
                      <div className="flex justify-between font-ibm-plex-mono text-tagline-3">
                        <span className="text-white/50">Base Score: {intel.base_score}/100</span>
                        <span className="text-opai-cyan">AI Adjustment: {intel.ai_adjustment >= 0 ? `+${intel.ai_adjustment}` : intel.ai_adjustment}</span>
                        <span className="text-opai-green font-bold">Final Score: {intel.final_score}/100</span>
                      </div>
                      {intel.fit_summary && <p className="font-inter-tight text-tagline-3 text-white/80 pt-1">{intel.fit_summary}</p>}
                    </div>

                    {intel.recommended_angle && (
                      <div className="p-3.5 rounded-xl bg-opai-purple/10 border border-opai-purple/20 text-tagline-3 text-white/90">
                        <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple block font-semibold">Recommended Angle:</span>
                        <span>{intel.recommended_angle}</span>
                      </div>
                    )}
                  </div>
                )}

                {/* Company & Details */}
                <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
                  <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Prospect Details</h3>
                  <div className="grid grid-cols-2 gap-4">
                    <div className="p-3.5 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-[11px] text-white/40 block">Email Address</span>
                      <span className="font-inter-tight text-tagline-3 text-white font-medium">{lead.email || 'N/A'}</span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-[11px] text-white/40 block">Email Verification</span>
                      <span className="font-ibm-plex-mono text-tagline-4 text-opai-green">{lead.email_status || 'UNKNOWN'}</span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-[11px] text-white/40 block">Company Account</span>
                      <span className="font-inter-tight text-tagline-3 text-white font-medium">{companyName}</span>
                    </div>
                    <div className="p-3.5 rounded-xl bg-background-6 border border-stroke-1/10">
                      <span className="font-ibm-plex-mono text-[11px] text-white/40 block">LinkedIn</span>
                      {lead.linkedin_url ? (
                        <a href={lead.linkedin_url} target="_blank" rel="noreferrer" className="font-ibm-plex-mono text-tagline-4 text-opai-cyan hover:underline">
                          View Profile
                        </a>
                      ) : (
                        <span className="font-ibm-plex-mono text-tagline-4 text-white/30">N/A</span>
                      )}
                    </div>
                  </div>
                </div>
              </div>

              {/* Sidebar */}
              <div className="space-y-6">
                <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
                  <h3 className="font-inter-tight text-tagline-2 font-semibold text-white">Prospect Metadata</h3>
                  <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
                    <div className="flex justify-between py-1 border-b border-stroke-1/5">
                      <span className="text-white/40">Status</span>
                      <span className="text-white">{lead.status}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-stroke-1/5">
                      <span className="text-white/40">Seniority</span>
                      <span className="text-white">{lead.seniority || 'Mid-Senior'}</span>
                    </div>
                    <div className="flex justify-between py-1 border-b border-stroke-1/5">
                      <span className="text-white/40">Department</span>
                      <span className="text-white">{lead.department || 'Growth / Executive'}</span>
                    </div>
                    <div className="flex justify-between py-1">
                      <span className="text-white/40">Created At</span>
                      <span className="text-white">{new Date(lead.created_at).toLocaleDateString()}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === 'ai_intel' && (
            <div className="space-y-6">
              <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 md:p-8 space-y-6">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-4">
                  <div>
                    <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                      Full Lead Intelligence & Signals
                    </h3>
                    <span className="font-ibm-plex-mono text-tagline-4 text-white/40">
                      Grounded analysis powered by Groq AI
                    </span>
                  </div>
                  <button
                    type="button"
                    disabled={personalizing}
                    onClick={handleGeneratePersonalization}
                    className="px-4 py-2 rounded-xl bg-opai-cyan text-black font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer disabled:opacity-50"
                  >
                    {personalizing ? '⏳ Generating Hooks...' : '✨ Generate Personalization Hooks'}
                  </button>
                </div>

                {intel ? (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="p-4 rounded-xl bg-background-6 border border-opai-green/20 space-y-2">
                      <span className="font-ibm-plex-mono text-tagline-4 text-opai-green block font-semibold">
                        🟢 Positive Signals
                      </span>
                      <ul className="space-y-1 font-inter-tight text-tagline-3 text-white/80">
                        {intel.positive_signals && intel.positive_signals.length > 0 ? (
                          intel.positive_signals.map((s, idx) => <li key={idx}>• {s}</li>)
                        ) : (
                          <li>• Target buyer persona criteria satisfied</li>
                        )}
                      </ul>
                    </div>

                    <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
                      <span className="font-ibm-plex-mono text-tagline-4 text-white/40 block font-semibold">
                        ⚠️ Missing Data Fields
                      </span>
                      <ul className="space-y-1 font-inter-tight text-tagline-3 text-white/60">
                        {intel.missing_information && intel.missing_information.length > 0 ? (
                          intel.missing_information.map((m, idx) => <li key={idx}>• {m}</li>)
                        ) : (
                          <li>• None flagged</li>
                        )}
                      </ul>
                    </div>
                  </div>
                ) : (
                  <div className="p-8 text-center bg-background-6 border border-stroke-1/10 rounded-xl space-y-3">
                    <p className="font-inter-tight text-tagline-3 text-white/60">
                      No AI analysis run yet for this prospect.
                    </p>
                    <button
                      type="button"
                      onClick={handleRunAnalysis}
                      disabled={analyzing}
                      className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-medium cursor-pointer"
                    >
                      {analyzing ? 'Analyzing...' : 'Run Qualification Analysis'}
                    </button>
                  </div>
                )}

                {/* Personalization Result Card */}
                {pers && (
                  <div className="p-5 rounded-2xl border border-opai-cyan/30 bg-background-6 space-y-3">
                    <span className="font-ibm-plex-mono text-tagline-4 text-opai-cyan uppercase font-semibold block">
                      Generated Grounded Hooks
                    </span>
                    <div className="space-y-2">
                      {pers.possible_openers && pers.possible_openers.map((op, idx) => (
                        <p key={idx} className="p-3 rounded-xl bg-background-5 text-tagline-3 text-white/90">
                          &quot;{op}&quot;
                        </p>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {activeTab === 'notes' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-6">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Prospect Notes</h3>

              <form onSubmit={handleAddNote} className="space-y-3">
                <textarea
                  rows={3}
                  value={newNoteContent}
                  onChange={(e) => setNewNoteContent(e.target.value)}
                  placeholder="Add a call note, meeting takeaway, or lead qualification detail..."
                  className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight placeholder:text-white/30 text-tagline-3"
                />
                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={savingNote || !newNoteContent.trim()}
                    className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 disabled:opacity-40 cursor-pointer"
                  >
                    {savingNote ? 'Saving...' : 'Add Note'}
                  </button>
                </div>
              </form>

              <div className="space-y-3">
                {notes.length === 0 ? (
                  <p className="font-inter-tight text-tagline-3 text-white/40 text-center py-6">
                    No notes recorded yet for this prospect.
                  </p>
                ) : (
                  notes.map((n) => (
                    <div key={n.id} className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-1">
                      <div className="flex justify-between items-center text-tagline-4 font-ibm-plex-mono text-white/40">
                        <span>{n.author_name || 'Team Member'}</span>
                        <span>{new Date(n.created_at).toLocaleDateString()}</span>
                      </div>
                      <p className="font-inter-tight text-tagline-3 text-white/80 whitespace-pre-wrap">{n.content}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {activeTab === 'timeline' && (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Activity Log</h3>
              {activities.length === 0 ? (
                <p className="font-inter-tight text-tagline-3 text-white/40 text-center py-6">
                  No recorded activities yet for this prospect.
                </p>
              ) : (
                <div className="space-y-3">
                  {activities.map((a) => (
                    <div key={a.id} className="flex items-start gap-3 p-3.5 rounded-xl bg-background-6 border border-stroke-1/10">
                      <div className="size-2 rounded-full bg-opai-purple mt-2" />
                      <div className="space-y-0.5 flex-1">
                        <span className="font-inter-tight text-tagline-3 text-white block font-medium">{a.description}</span>
                        <span className="font-ibm-plex-mono text-[11px] text-white/40">
                          {new Date(a.created_at).toLocaleString()}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </RevealAnimation>

      {/* AI Email Draft Generator Modal */}
      {showEmailModal && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="bg-background-5 border border-stroke-1/20 rounded-2xl max-w-2xl w-full p-6 md:p-8 space-y-6 max-h-[90vh] overflow-y-auto shadow-2xl">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-4">
              <div>
                <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple uppercase">
                  AI Draft Assistant
                </span>
                <h3 className="font-instrument-serif text-2xl text-white">Personalized Cold Email Draft</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowEmailModal(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-xl cursor-pointer"
              >
                ✕
              </button>
            </div>

            {/* Tone Selector */}
            <div className="flex items-center gap-3">
              <span className="font-ibm-plex-mono text-tagline-4 text-white/50">Tone:</span>
              {['Professional', 'Friendly', 'Concise', 'Consultative'].map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => {
                    setDraftTone(t);
                    handleGenerateEmailDraft(t);
                  }}
                  className={`px-3 py-1 rounded-lg font-ibm-plex-mono text-tagline-4 cursor-pointer transition-colors ${
                    draftTone === t ? 'bg-opai-purple text-white' : 'bg-background-6 text-white/60 hover:text-white'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>

            {/* Draft Result */}
            {generatingDraft ? (
              <div className="p-8 text-center text-white/50 font-ibm-plex-mono animate-pulse">
                Generating draft with Groq AI Engine...
              </div>
            ) : emailDraft ? (
              <div className="space-y-4">
                <div>
                  <label className="font-ibm-plex-mono text-tagline-4 text-white/40 block mb-1">Subject</label>
                  <input
                    type="text"
                    value={emailDraft.subject}
                    onChange={(e) => setEmailDraft({ ...emailDraft, subject: e.target.value })}
                    className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight"
                  />
                </div>

                <div>
                  <label className="font-ibm-plex-mono text-tagline-4 text-white/40 block mb-1">Message Body</label>
                  <textarea
                    rows={6}
                    value={emailDraft.body}
                    onChange={(e) => setEmailDraft({ ...emailDraft, body: e.target.value })}
                    className="w-full bg-background-6 border border-stroke-1/15 rounded-xl p-3 text-white font-inter-tight"
                  />
                </div>

                <div className="flex items-center justify-between pt-2">
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-green">
                    ✓ Grounded Personalization Generated
                  </span>
                  <div className="flex items-center gap-3">
                    <button
                      type="button"
                      onClick={() => {
                        navigator.clipboard.writeText(`${emailDraft.subject}\n\n${emailDraft.body}`);
                        toast.success('Draft copied to clipboard');
                      }}
                      className="px-4 py-2 rounded-xl bg-background-6 text-white font-ibm-plex-mono text-tagline-3 hover:bg-background-4 cursor-pointer"
                    >
                      📋 Copy Draft
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setShowEmailModal(false);
                      }}
                      className="px-5 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
                    >
                      Done
                    </button>
                  </div>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
