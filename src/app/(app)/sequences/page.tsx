'use client';

import { useEffect, useState } from 'react';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { useTheme } from '@/src/context/ThemeContext';
import { useToast } from '@/src/context/ToastContext';
import {
  addStep,
  createSequence,
  deleteSequence,
  deleteStep,
  getSequences,
  Sequence,
  SequenceStep,
  updateStep,
} from '@/src/lib/api/sequences';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { LayersIcon, MailIcon, TrashIcon, ZapIcon } from '@/src/components/shared/icons/untitled-icons';

export default function SequenceBuilderPage() {
  const { theme } = useTheme();
  const toast = useToast();
  const isLight = theme === 'light';

  const [workspaceId, setWorkspaceId] = useState('');
  const [sequences, setSequences] = useState<Sequence[]>([]);
  const [selectedSeqId, setSelectedSeqId] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  // Create Sequence Modal
  const [showNewModal, setShowNewModal] = useState(false);
  const [newSeqName, setNewSeqName] = useState('');
  const [newSeqDesc, setNewSeqDesc] = useState('');

  // Edit Step Modal
  const [editingStep, setEditingStep] = useState<SequenceStep | null>(null);
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [delayValue, setDelayValue] = useState(2);
  const [delayUnit, setDelayUnit] = useState('DAYS');

  const selectedSeq = sequences.find((s) => s.id === selectedSeqId) || null;

  const loadSequences = async (preferredId?: string) => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) {
        setSequences([]);
        return;
      }
      const list = await getSequences(undefined, wsId);
      setSequences(list);
      const nextId = preferredId || selectedSeqId || list[0]?.id || '';
      setSelectedSeqId(list.some((s) => s.id === nextId) ? nextId : (list[0]?.id || ''));
    } catch (err: unknown) {
      toast.error('Failed to load sequences', err instanceof Error ? err.message : 'Error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadSequences();
  }, []);

  const handleCreateSequence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!workspaceId || !newSeqName.trim()) return;
    try {
      setSaving(true);
      const created = await createSequence({
        workspace_id: workspaceId,
        name: newSeqName.trim(),
        description: newSeqDesc.trim() || undefined,
      });
      setShowNewModal(false);
      setNewSeqName('');
      setNewSeqDesc('');
      toast.success('Sequence created', created.name);
      await loadSequences(created.id);
    } catch (err: unknown) {
      toast.error('Create failed', err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteSequence = async (seqId: string) => {
    try {
      await deleteSequence(seqId);
      toast.info('Sequence deleted');
      await loadSequences('');
    } catch (err: unknown) {
      toast.error('Delete failed', err instanceof Error ? err.message : 'Error');
    }
  };

  const handleAddStep = async (type: 'EMAIL' | 'WAIT' | 'END') => {
    if (!selectedSeq) return;
    try {
      setSaving(true);
      await addStep(selectedSeq.id, {
        step_type: type,
        order_index: selectedSeq.steps.length,
        delay_value: type === 'WAIT' ? 2 : 0,
        delay_unit: 'DAYS',
        subject_template: type === 'EMAIL' ? 'Quick idea for {{company}}' : undefined,
        body_template: type === 'EMAIL' ? 'Hi {{first_name}},\n\nThought this might be relevant for {{company}}.' : undefined,
      });
      toast.success(`Added ${type} step`);
      await loadSequences(selectedSeq.id);
    } catch (err: unknown) {
      toast.error('Could not add step', err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const openEditModal = (st: SequenceStep) => {
    setEditingStep(st);
    setSubject(st.subject_template || '');
    setBody(st.body_template || '');
    setDelayValue(st.delay_value ?? st.delay_days ?? 2);
    setDelayUnit(st.delay_unit || 'DAYS');
  };

  const handleSaveStep = async () => {
    if (!selectedSeq || !editingStep) return;
    try {
      setSaving(true);
      await updateStep(selectedSeq.id, editingStep.id, {
        subject_template: editingStep.step_type === 'EMAIL' ? subject : undefined,
        body_template: editingStep.step_type === 'EMAIL' ? body : undefined,
        delay_value: editingStep.step_type === 'WAIT' ? Number(delayValue) : undefined,
        delay_unit: editingStep.step_type === 'WAIT' ? delayUnit : undefined,
      });
      setEditingStep(null);
      toast.success('Step updated');
      await loadSequences(selectedSeq.id);
    } catch (err: unknown) {
      toast.error('Save failed', err instanceof Error ? err.message : 'Error');
    } finally {
      setSaving(false);
    }
  };

  const handleDeleteStep = async (stepId: string) => {
    if (!selectedSeq) return;
    try {
      await deleteStep(selectedSeq.id, stepId);
      toast.info('Step removed');
      await loadSequences(selectedSeq.id);
    } catch (err: unknown) {
      toast.error('Delete failed', err instanceof Error ? err.message : 'Error');
    }
  };

  return (
    <div className="space-y-8 max-w-5xl pb-12">
      <RevealAnimation>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className={`font-inter-tight text-heading-3 md:text-heading-2 font-bold ${isLight ? 'text-slate-900' : 'text-white'}`}>
              Visual Sequence Builder
            </h1>
            <p className={`font-inter-tight text-tagline-2 mt-1 ${isLight ? 'text-slate-600' : 'text-white/50'}`}>
              Build and persist multi-touch outbound email sequences directly in your workspace.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setShowNewModal(true)}
              className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
            >
              + New Sequence
            </button>
            {selectedSeq && (
              <>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => handleAddStep('EMAIL')}
                  className="px-4 py-2 rounded-xl bg-indigo-600 text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer disabled:opacity-50"
                >
                  + Email Step
                </button>
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => handleAddStep('WAIT')}
                  className={`px-4 py-2 rounded-xl border font-ibm-plex-mono text-tagline-3 cursor-pointer disabled:opacity-50 ${
                    isLight ? 'bg-slate-100 border-slate-200 text-slate-800' : 'bg-background-5 border-stroke-1/20 text-white'
                  }`}
                >
                  + Wait Delay
                </button>
              </>
            )}
          </div>
        </div>
      </RevealAnimation>

      {loading ? (
        <div className="p-10 text-center font-ibm-plex-mono text-tagline-3 text-white/50">Loading sequences...</div>
      ) : sequences.length === 0 ? (
        <EmptyState
          icon="⇄"
          title="No Sequences Yet"
          description="Create your first reusable multi-step sequence to power outbound campaigns."
          action={{ label: '+ Create Sequence', onClick: () => setShowNewModal(true) }}
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Sequence list */}
          <div className="space-y-2">
            {sequences.map((seq) => (
              <div
                key={seq.id}
                onClick={() => setSelectedSeqId(seq.id)}
                className={`p-4 rounded-xl border cursor-pointer transition-all flex items-start justify-between gap-2 ${
                  seq.id === selectedSeqId
                    ? 'border-opai-purple bg-opai-purple/10'
                    : isLight
                    ? 'bg-white border-slate-200 hover:border-indigo-300'
                    : 'bg-background-5 border-stroke-1/10 hover:border-stroke-1/30'
                }`}
              >
                <div>
                  <div className={`font-inter-tight font-semibold text-sm ${isLight ? 'text-slate-900' : 'text-white'}`}>
                    {seq.name}
                  </div>
                  <div className="font-ibm-plex-mono text-[11px] text-white/50 mt-0.5">
                    {seq.steps.length} step{seq.steps.length === 1 ? '' : 's'}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDeleteSequence(seq.id);
                  }}
                  className="p-1.5 text-white/40 hover:text-rose-400 cursor-pointer"
                  title="Delete sequence"
                >
                  <TrashIcon className="size-4" />
                </button>
              </div>
            ))}
          </div>

          {/* Steps timeline */}
          <div className={`lg:col-span-2 rounded-2xl border p-6 md:p-8 space-y-6 ${
            isLight ? 'bg-white border-slate-200 shadow-sm text-slate-900' : 'bg-background-5 border-stroke-1/10 text-white'
          }`}>
            <div className="flex items-center justify-between">
              <div className={`flex items-center gap-2 font-ibm-plex-mono text-tagline-3 font-semibold ${isLight ? 'text-indigo-600' : 'text-opai-cyan'}`}>
                <LayersIcon className="size-4" />
                <span>{selectedSeq?.name}</span>
              </div>
              <span className="font-ibm-plex-mono text-[11px] text-white/40">Persisted in PostgreSQL</span>
            </div>

            {selectedSeq && selectedSeq.steps.length === 0 ? (
              <p className="text-sm text-white/50 font-inter-tight">
                No steps yet. Add an Email Step or Wait Delay above.
              </p>
            ) : (
              <div className={`space-y-4 pl-6 border-l-2 ${isLight ? 'border-indigo-200' : 'border-stroke-1/20'}`}>
                {selectedSeq?.steps.map((st, idx) => (
                  <div
                    key={st.id}
                    className={`p-4 rounded-xl border flex items-start justify-between gap-4 ${
                      isLight ? 'bg-slate-50 border-slate-200' : 'bg-background-6 border-stroke-1/10'
                    }`}
                  >
                    <div className="space-y-1">
                      <div className="flex items-center gap-2 font-ibm-plex-mono text-xs text-opai-purple font-semibold">
                        {st.step_type === 'EMAIL' ? <MailIcon className="size-4" /> : <ZapIcon className="size-4" />}
                        <span>STEP {idx + 1} • {st.step_type}</span>
                      </div>
                      {st.step_type === 'EMAIL' && (
                        <>
                          <div className={`font-inter-tight font-medium text-sm ${isLight ? 'text-slate-900' : 'text-white'}`}>
                            {st.subject_template || '(No subject)'}
                          </div>
                          <div className="font-inter-tight text-xs text-white/50 line-clamp-2 whitespace-pre-wrap">
                            {st.body_template}
                          </div>
                        </>
                      )}
                      {st.step_type === 'WAIT' && (
                        <div className="font-ibm-plex-mono text-xs text-white/70">
                          Wait {st.delay_value ?? st.delay_days} {(st.delay_unit || 'DAYS').toLowerCase()}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {(st.step_type === 'EMAIL' || st.step_type === 'WAIT') && (
                        <button
                          type="button"
                          onClick={() => openEditModal(st)}
                          className="px-3 py-1 rounded-lg bg-white/5 border border-white/10 font-ibm-plex-mono text-xs hover:bg-white/10 cursor-pointer"
                        >
                          Edit
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => handleDeleteStep(st.id)}
                        className="p-1.5 text-white/40 hover:text-rose-400 cursor-pointer"
                        title="Remove step"
                      >
                        <TrashIcon className="size-4" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* New Sequence Modal */}
      {showNewModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleCreateSequence}
            className="w-full max-w-md rounded-2xl border border-stroke-1/20 bg-background-5 p-6 space-y-4"
          >
            <h3 className="font-instrument-serif text-2xl text-white">Create Sequence</h3>
            <input
              type="text"
              required
              placeholder="Sequence name (e.g. SaaS Founder Outbound)"
              value={newSeqName}
              onChange={(e) => setNewSeqName(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-background-6 border border-stroke-1/20 text-white"
            />
            <textarea
              rows={3}
              placeholder="Optional description"
              value={newSeqDesc}
              onChange={(e) => setNewSeqDesc(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-background-6 border border-stroke-1/20 text-white"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowNewModal(false)}
                className="px-4 py-2 rounded-xl border border-stroke-1/20 text-white/70 font-ibm-plex-mono text-xs cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-xs font-semibold cursor-pointer"
              >
                {saving ? 'Creating...' : 'Create Sequence'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Edit Step Modal */}
      {editingStep && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <div className="w-full max-w-lg rounded-2xl border border-stroke-1/20 bg-background-5 p-6 space-y-4">
            <h3 className="font-instrument-serif text-2xl text-white">
              Edit {editingStep.step_type} Step
            </h3>

            {editingStep.step_type === 'EMAIL' ? (
              <>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="Subject template"
                  className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white"
                />
                <div className="flex flex-wrap gap-2">
                  {['{{first_name}}', '{{company}}', '{{job_title}}'].map((tag) => (
                    <button
                      key={tag}
                      type="button"
                      onClick={() => setBody((prev) => `${prev} ${tag}`)}
                      className="px-2 py-1 rounded bg-white/5 border border-white/10 font-ibm-plex-mono text-[11px] text-opai-cyan cursor-pointer"
                    >
                      + {tag}
                    </button>
                  ))}
                </div>
                <textarea
                  rows={6}
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white font-inter-tight"
                />
              </>
            ) : (
              <div className="flex gap-3">
                <input
                  type="number"
                  min={1}
                  value={delayValue}
                  onChange={(e) => setDelayValue(Number(e.target.value))}
                  className="w-32 px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white"
                />
                <select
                  value={delayUnit}
                  onChange={(e) => setDelayUnit(e.target.value)}
                  className="flex-1 px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/20 text-white"
                >
                  <option value="DAYS">Days</option>
                  <option value="HOURS">Hours</option>
                </select>
              </div>
            )}

            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setEditingStep(null)}
                className="px-4 py-2 rounded-xl border border-stroke-1/20 text-white/70 font-ibm-plex-mono text-xs cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={saving}
                onClick={handleSaveStep}
                className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-xs font-semibold cursor-pointer"
              >
                {saving ? 'Saving...' : 'Save Step'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
