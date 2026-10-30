'use client';

import { useState, useEffect } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import StatCard from '@/src/components/app/stat-card/stat-card';
import {
  getEmailTemplates,
  createEmailTemplate,
  generateAiTemplate,
  EmailTemplateItem,
} from '@/src/lib/api/templates';
import { getActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { SparklesIcon, PlusIcon, RefreshCwIcon } from '@/src/components/shared/icons/untitled-icons';

export default function TemplatesPage() {
  const workspaceId = getActiveWorkspaceId();
  const [templates, setTemplates] = useState<EmailTemplateItem[]>([]);
  const [loading, setLoading] = useState(true);

  // AI Modal State
  const [showAiModal, setShowAiModal] = useState(false);
  const [aiObjective, setAiObjective] = useState('');
  const [aiAudience, setAiAudience] = useState('');
  const [aiTone, setAiTone] = useState('Professional');
  const [generating, setGenerating] = useState(false);

  // Manual Create Modal State
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [tmplName, setTmplName] = useState('');
  const [tmplCategory, setTmplCategory] = useState('Cold Outreach');
  const [tmplSubject, setTmplSubject] = useState('');
  const [tmplBody, setTmplBody] = useState('');
  const [saving, setSaving] = useState(false);

  const loadTemplates = async () => {
    try {
      setLoading(true);
      const data = await getEmailTemplates(workspaceId);
      setTemplates(data || []);
    } catch (err) {
      console.error('Error loading templates:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadTemplates();
  }, [workspaceId]);

  const handleGenerateAi = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiObjective.trim() || !aiAudience.trim()) return;

    try {
      setGenerating(true);
      const res = await generateAiTemplate(aiObjective.trim(), aiAudience.trim(), aiTone);

      // Automatically save to templates
      await createEmailTemplate({
        workspace_id: workspaceId,
        name: `AI: ${aiObjective.slice(0, 30)}`,
        category: res.recommended_category || 'Cold Outreach',
        subject: res.subject,
        body: res.body,
        tone: res.recommended_tone || aiTone,
      });

      setShowAiModal(false);
      setAiObjective('');
      setAiAudience('');
      await loadTemplates();
    } catch (err: any) {
      alert(`AI Template generation failed: ${err?.message || err}`);
    } finally {
      setGenerating(false);
    }
  };

  const handleManualCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tmplName.trim() || !tmplSubject.trim() || !tmplBody.trim()) return;

    try {
      setSaving(true);
      await createEmailTemplate({
        workspace_id: workspaceId,
        name: tmplName.trim(),
        category: tmplCategory,
        subject: tmplSubject.trim(),
        body: tmplBody.trim(),
        tone: 'Professional',
      });

      setShowCreateModal(false);
      setTmplName('');
      setTmplSubject('');
      setTmplBody('');
      await loadTemplates();
    } catch (err: any) {
      alert(`Failed to save template: ${err?.message || err}`);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 max-w-7xl">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Email Template Catalog
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              High-converting cold outreach email templates with liquid variable tags and AI copy generation.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={loadTemplates}
              className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-white/70 hover:text-white transition-all cursor-pointer"
            >
              <RefreshCwIcon className="size-4" />
            </button>
            <button
              type="button"
              onClick={() => setShowCreateModal(true)}
              className="px-4 py-2.5 rounded-xl bg-background-5 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3 hover:bg-background-4 transition-all cursor-pointer"
            >
              + New Template
            </button>
            <button
              type="button"
              onClick={() => setShowAiModal(true)}
              className="px-5 py-2.5 rounded-xl bg-linear-to-r from-opai-purple to-opai-indigo text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 transition-opacity cursor-pointer shadow-lg shadow-opai-purple/20 flex items-center gap-2"
            >
              <SparklesIcon className="size-4 text-white" />
              <span>Generate AI Template</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* KPI Cards */}
      <RevealAnimation delay={0.06} instant>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard title="Total Templates" value={templates.length.toString()} subtitle="Library Size" accentColor="purple" icon="📄" />
          <StatCard title="Liquid Variables" value="{{first_name}}, {{company}}" subtitle="Dynamic Personalization" accentColor="cyan" icon="🏷️" />
          <StatCard title="AI Copilot" value="Groq Llama 3.3" subtitle="Cloud Inference" accentColor="green" icon="🤖" />
          <StatCard title="Outbound Ready" value="Verified" subtitle="Spam Safe Copy" accentColor="lemon" icon="⭐" />
        </div>
      </RevealAnimation>

      {/* Templates List */}
      {loading ? (
        <div className="space-y-4">
          <CardSkeleton />
          <CardSkeleton />
        </div>
      ) : templates.length === 0 ? (
        <EmptyState
          icon="📄"
          title="No Email Templates Yet"
          description="Create customized email templates or generate high-converting outreach copy with AI."
          action={{
            label: 'Generate AI Template',
            onClick: () => setShowAiModal(true),
          }}
        />
      ) : (
        <RevealAnimation delay={0.1}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {templates.map((tmpl) => (
              <div key={tmpl.id} className="bg-background-6 border border-stroke-1/10 rounded-2xl p-6 space-y-3 flex flex-col justify-between">
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="font-ibm-plex-mono text-[11px] bg-opai-purple/15 text-opai-purple border border-opai-purple/30 px-2.5 py-0.5 rounded-md font-semibold">
                      {tmpl.category || 'Cold Outreach'}
                    </span>
                    {tmpl.is_system && (
                      <span className="font-ibm-plex-mono text-[10px] text-white/40 border border-white/10 px-2 py-0.5 rounded">
                        SYSTEM PRESET
                      </span>
                    )}
                  </div>
                  <h3 className="font-instrument-serif text-2xl text-white">{tmpl.name}</h3>
                  <div className="p-3 rounded-xl bg-background-5 border border-stroke-1/10 space-y-1">
                    <span className="font-ibm-plex-mono text-[10px] text-white/40 block">Subject:</span>
                    <p className="font-inter-tight text-tagline-3 text-white font-medium">&quot;{tmpl.subject}&quot;</p>
                  </div>
                  <div className="p-3 rounded-xl bg-background-5 border border-stroke-1/5">
                    <span className="font-ibm-plex-mono text-[10px] text-white/40 block mb-1">Body Preview:</span>
                    <p className="font-inter-tight text-tagline-4 text-white/70 whitespace-pre-wrap line-clamp-4">
                      {tmpl.body}
                    </p>
                  </div>
                </div>

                <div className="flex justify-end pt-2">
                  <button
                    type="button"
                    onClick={() => {
                      navigator.clipboard.writeText(`${tmpl.subject}\n\n${tmpl.body}`);
                      alert('Template copied to clipboard!');
                    }}
                    className="px-3.5 py-1.5 rounded-xl bg-white/5 border border-white/10 text-white/80 font-ibm-plex-mono text-xs hover:text-white hover:bg-white/10 transition-colors cursor-pointer"
                  >
                    📋 Copy Template
                  </button>
                </div>
              </div>
            ))}
          </div>
        </RevealAnimation>
      )}

      {/* Modal for AI Template Generation */}
      {showAiModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-background-6 border border-stroke-1/10 rounded-2xl max-w-xl w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
              <h3 className="font-instrument-serif text-2xl text-white">Generate AI Email Template</h3>
              <button
                type="button"
                onClick={() => setShowAiModal(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-xl cursor-pointer"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleGenerateAi} className="space-y-4 font-inter-tight text-tagline-3">
              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Campaign Objective</label>
                <input
                  type="text"
                  required
                  value={aiObjective}
                  onChange={(e) => setAiObjective(e.target.value)}
                  placeholder="e.g. Book a 5-min demo for AI sales pipeline software"
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple font-inter-tight"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Target Audience</label>
                <input
                  type="text"
                  required
                  value={aiAudience}
                  onChange={(e) => setAiAudience(e.target.value)}
                  placeholder="e.g. VP Sales & Growth Leaders at Series A B2B SaaS"
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple font-inter-tight"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Tone</label>
                <select
                  value={aiTone}
                  onChange={(e) => setAiTone(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple font-inter-tight cursor-pointer"
                >
                  <option value="Professional">Professional</option>
                  <option value="Direct">Direct</option>
                  <option value="Consultative">Consultative</option>
                  <option value="Friendly">Friendly</option>
                </select>
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-stroke-1/10">
                <button
                  type="button"
                  onClick={() => setShowAiModal(false)}
                  className="px-4 py-2 rounded-xl bg-background-5 text-white/70 hover:text-white cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={generating}
                  className="px-5 py-2 rounded-xl bg-linear-to-r from-opai-purple to-opai-indigo text-white font-ibm-plex-mono font-medium hover:opacity-90 disabled:opacity-50 cursor-pointer"
                >
                  {generating ? 'Synthesizing Copy...' : 'Generate & Save'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Modal for Manual Template Creation */}
      {showCreateModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-background-6 border border-stroke-1/10 rounded-2xl max-w-xl w-full p-6 space-y-4 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
              <h3 className="font-instrument-serif text-2xl text-white">Create Custom Template</h3>
              <button
                type="button"
                onClick={() => setShowCreateModal(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-xl cursor-pointer"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleManualCreate} className="space-y-4 font-inter-tight text-tagline-3">
              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Template Name</label>
                <input
                  type="text"
                  required
                  value={tmplName}
                  onChange={(e) => setTmplName(e.target.value)}
                  placeholder="e.g. Cold Intro - Problem Agitation"
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Category</label>
                <select
                  value={tmplCategory}
                  onChange={(e) => setTmplCategory(e.target.value)}
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple"
                >
                  <option value="Cold Outreach">Cold Outreach</option>
                  <option value="Follow-up">Follow-up</option>
                  <option value="Meeting Request">Meeting Request</option>
                  <option value="Break-up">Break-up Email</option>
                </select>
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Subject Line</label>
                <input
                  type="text"
                  required
                  value={tmplSubject}
                  onChange={(e) => setTmplSubject(e.target.value)}
                  placeholder="e.g. Quick idea for {{company}}"
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div>
                <label className="block font-ibm-plex-mono text-tagline-4 text-white/70 mb-1">Email Body Copy</label>
                <textarea
                  rows={5}
                  required
                  value={tmplBody}
                  onChange={(e) => setTmplBody(e.target.value)}
                  placeholder="Hi {{first_name}},..."
                  className="w-full px-3 py-2.5 rounded-xl bg-background-5 border border-stroke-1/10 text-white focus:outline-none focus:border-opai-purple font-inter-tight"
                />
              </div>

              <div className="flex justify-end gap-3 pt-4 border-t border-stroke-1/10">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-xl bg-background-5 text-white/70 hover:text-white cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-5 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono font-medium hover:opacity-90 disabled:opacity-50 cursor-pointer"
                >
                  {saving ? 'Saving...' : 'Save Template'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
