'use client';

import { useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { useTheme } from '@/src/context/ThemeContext';
import {
  MailIcon,
  ZapIcon,
  LayersIcon,
  SparklesIcon,
} from '@/src/components/shared/icons/untitled-icons';

interface Step {
  id: string;
  type: 'EMAIL' | 'WAIT' | 'END';
  subject?: string;
  body?: string;
  delayDays?: number;
}

export default function SequenceBuilderPage() {
  const { theme } = useTheme();
  const isLight = theme === 'light';

  const [steps, setSteps] = useState<Step[]>([
    { id: '1', type: 'EMAIL', subject: 'Quick idea for {{company}}', body: 'Hi {{first_name}},\n\nI saw your team is leading growth at {{company}}.' },
    { id: '2', type: 'WAIT', delayDays: 3 },
    { id: '3', type: 'EMAIL', subject: 'Follow-up on {{company}} audit', body: 'Hi {{first_name}},\n\nFollowing up on my previous note...' },
    { id: '4', type: 'END' },
  ]);

  // Step Editing Modal
  const [editingStep, setEditingStep] = useState<Step | null>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');

  function openEditModal(st: Step) {
    if (st.type !== 'EMAIL') return;
    setEditingStep(st);
    setSubject(st.subject || '');
    setBody(st.body || '');
  }

  function saveStep() {
    if (!editingStep) return;
    setSteps((prev) =>
      prev.map((s) => (s.id === editingStep.id ? { ...s, subject, body } : s))
    );
    setEditingStep(null);
  }

  function addStep(type: 'EMAIL' | 'WAIT') {
    const newId = String(Date.now());
    const endStep = steps.find((s) => s.type === 'END');
    const filtered = steps.filter((s) => s.type !== 'END');

    let newStep: Step;
    if (type === 'EMAIL') {
      newStep = { id: newId, type: 'EMAIL', subject: 'New Step Subject', body: 'Hi {{first_name}},' };
    } else {
      newStep = { id: newId, type: 'WAIT', delayDays: 2 };
    }

    setSteps([...filtered, newStep, endStep || { id: 'end', type: 'END' }]);
  }

  function insertVariable(varTag: string) {
    setBody((prev) => prev + ` ${varTag}`);
  }

  return (
    <div className="space-y-8 max-w-4xl pb-12">
      {/* Header */}
      <RevealAnimation>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className={`font-inter-tight text-heading-3 md:text-heading-2 font-bold ${isLight ? 'text-slate-900' : 'text-white'}`}>
              Visual Sequence Builder
            </h1>
            <p className={`font-inter-tight text-tagline-2 mt-1 ${isLight ? 'text-slate-600' : 'text-white/50'}`}>
              Design multi-touch automated email flows with delays, variables & AI text assistance.
            </p>
          </div>

          <div className="flex gap-2">
            <button
              onClick={() => addStep('EMAIL')}
              className={`px-4 py-2 rounded-xl font-ibm-plex-mono text-tagline-3 font-semibold transition-all cursor-pointer shadow-xs ${
                isLight ? 'bg-indigo-600 text-white hover:bg-indigo-700' : 'bg-opai-purple text-white hover:bg-opai-purple/90'
              }`}
            >
              + Add Email Step
            </button>
            <button
              onClick={() => addStep('WAIT')}
              className={`px-4 py-2 rounded-xl border font-ibm-plex-mono text-tagline-3 transition-all cursor-pointer ${
                isLight
                  ? 'bg-slate-100 border-slate-200 text-slate-800 hover:bg-slate-200'
                  : 'bg-background-5 border-stroke-1/20 text-white hover:bg-background-4'
              }`}
            >
              + Add Wait Delay
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Visual Flow Node Timeline */}
      <RevealAnimation delay={0.1}>
        <div className={`rounded-2xl border p-6 md:p-8 space-y-6 transition-all ${
          isLight ? 'bg-white border-slate-200/90 shadow-sm text-slate-900' : 'bg-background-5 border-stroke-1/10 text-white shadow-xl'
        }`}>
          <div className={`flex items-center gap-3 font-ibm-plex-mono text-tagline-3 font-semibold ${isLight ? 'text-indigo-600' : 'text-opai-cyan'}`}>
            <span className="size-3 rounded-full bg-indigo-600 dark:bg-opai-cyan animate-pulse" />
            <span>START SEQUENCE</span>
          </div>

          {/* Steps List */}
          <div className={`space-y-4 relative pl-6 border-l-2 ${isLight ? 'border-indigo-200' : 'border-stroke-1/20'}`}>
            {steps.map((st, idx) => (
              <div key={st.id} className="relative group">
                <div className={`absolute -left-[31px] top-4 size-4 rounded-full border-2 ${
                  isLight ? 'bg-white border-indigo-600' : 'bg-background-5 border-opai-purple'
                }`} />

                {st.type === 'EMAIL' && (
                  <div
                    onClick={() => openEditModal(st)}
                    className={`p-5 rounded-xl border transition-all cursor-pointer space-y-2 ${
                      isLight
                        ? 'bg-slate-50 border-slate-200 hover:border-indigo-300 hover:bg-indigo-50/50'
                        : 'bg-background-6 border-stroke-1/10 hover:border-opai-purple/50'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className={`flex items-center gap-2 font-ibm-plex-mono text-tagline-3 font-bold ${
                        isLight ? 'text-indigo-700' : 'text-opai-purple'
                      }`}>
                        <MailIcon className="size-4" />
                        <span>EMAIL STEP {idx + 1}</span>
                      </span>
                      <span className={`font-ibm-plex-mono text-tagline-4 ${isLight ? 'text-slate-400' : 'text-white/40'}`}>
                        Click to Edit
                      </span>
                    </div>
                    <h4 className={`font-inter-tight text-tagline-2 font-bold ${isLight ? 'text-slate-900' : 'text-white'}`}>{st.subject}</h4>
                    <p className={`font-inter-tight text-tagline-3 line-clamp-2 ${isLight ? 'text-slate-600' : 'text-white/60'}`}>{st.body}</p>
                  </div>
                )}

                {st.type === 'WAIT' && (
                  <div className={`p-4 rounded-xl border border-dashed flex items-center justify-between font-ibm-plex-mono text-tagline-3 ${
                    isLight
                      ? 'bg-slate-50 border-slate-300 text-slate-700'
                      : 'bg-background-6/60 border-stroke-1/20 text-white/70'
                  }`}>
                    <span className="flex items-center gap-2">
                      <ZapIcon className="size-4 text-amber-500" />
                      <span>WAIT {st.delayDays} DAYS</span>
                    </span>
                    <span className={`text-xs ${isLight ? 'text-slate-400' : 'text-white/30'}`}>Delay before next step</span>
                  </div>
                )}

                {st.type === 'END' && (
                  <div className={`p-4 rounded-xl border font-ibm-plex-mono text-tagline-3 flex items-center gap-2 ${
                    isLight
                      ? 'bg-slate-100 border-slate-200 text-slate-500'
                      : 'bg-background-6/30 border-stroke-1/10 text-white/40'
                  }`}>
                    <LayersIcon className="size-4" />
                    <span>END SEQUENCE</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </RevealAnimation>

      {/* Edit Email Step Modal */}
      {editingStep && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-xs p-4">
          <div className={`w-full max-w-xl rounded-2xl border p-6 space-y-4 ${
            isLight ? 'bg-white border-slate-200 text-slate-900 shadow-2xl' : 'bg-background-5 border-stroke-1/10 text-white'
          }`}>
            <div className={`flex items-center justify-between border-b pb-3 ${isLight ? 'border-slate-200' : 'border-stroke-1/10'}`}>
              <h3 className={`font-inter-tight text-heading-4 font-bold ${isLight ? 'text-slate-900' : 'text-white'}`}>
                Edit Sequence Email Step
              </h3>
              <button onClick={() => setEditingStep(null)} className={`text-sm cursor-pointer ${isLight ? 'text-slate-400 hover:text-slate-900' : 'text-white/40 hover:text-white'}`}>
                ✕
              </button>
            </div>

            <div>
              <label className={`block font-ibm-plex-mono text-tagline-4 mb-1 ${isLight ? 'text-slate-600' : 'text-white/70'}`}>
                Subject Template
              </label>
              <input
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                className={`w-full border rounded-xl px-4 py-2 font-inter-tight ${
                  isLight ? 'bg-slate-50 border-slate-200 text-slate-900' : 'bg-background-6 border-stroke-1/10 text-white'
                }`}
              />
            </div>

            {/* Variable Insertion Bar */}
            <div className="space-y-1">
              <span className={`font-ibm-plex-mono text-tagline-4 block ${isLight ? 'text-slate-500' : 'text-white/50'}`}>
                Insert Template Variables:
              </span>
              <div className="flex flex-wrap gap-1.5 font-ibm-plex-mono text-tagline-4">
                {['{{first_name}}', '{{last_name}}', '{{company}}', '{{job_title}}', '{{workspace_name}}'].map((v) => (
                  <button
                    key={v}
                    onClick={() => insertVariable(v)}
                    className={`px-2 py-0.5 rounded border text-xs cursor-pointer ${
                      isLight
                        ? 'bg-indigo-50 border-indigo-200 text-indigo-700 hover:bg-indigo-100'
                        : 'bg-background-6 border-stroke-1/10 text-opai-purple hover:bg-opai-purple/10'
                    }`}
                  >
                    {v}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className={`block font-ibm-plex-mono text-tagline-4 mb-1 ${isLight ? 'text-slate-600' : 'text-white/70'}`}>
                Body Template
              </label>
              <textarea
                rows={6}
                value={body}
                onChange={(e) => setBody(e.target.value)}
                className={`w-full border rounded-xl px-4 py-3 font-inter-tight font-normal ${
                  isLight ? 'bg-slate-50 border-slate-200 text-slate-900' : 'bg-background-6 border-stroke-1/10 text-white'
                }`}
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <button
                onClick={() => setEditingStep(null)}
                className={`px-4 py-2 rounded-xl font-ibm-plex-mono cursor-pointer ${
                  isLight ? 'bg-slate-100 text-slate-700 hover:bg-slate-200' : 'bg-background-6 text-white/70 hover:bg-background-5'
                }`}
              >
                Cancel
              </button>
              <button
                onClick={saveStep}
                className={`px-5 py-2 rounded-xl font-ibm-plex-mono font-semibold cursor-pointer text-white ${
                  isLight ? 'bg-indigo-600 hover:bg-indigo-700' : 'bg-opai-purple hover:bg-opai-purple/90'
                }`}
              >
                Save Step
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
