'use client';

import { useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { createAutomation, dryRunTestAutomation } from '@/src/lib/api/automations';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';

const TRIGGER_OPTIONS = [
  { id: 'INTERESTED_REPLY', label: 'Interested Reply Received', icon: '📬', desc: 'Fires when prospect sends an interested cold email reply' },
  { id: 'LEAD_QUALIFIED', label: 'Lead Qualified by AI', icon: '🧠', desc: 'Fires when AI Lead Scoring scores lead above threshold' },
  { id: 'LEAD_CREATED', label: 'New Lead Added', icon: '👤', desc: 'Fires when new prospect is created or imported via CSV/API' },
  { id: 'MEETING_REPLY', label: 'Meeting Requested', icon: '📅', desc: 'Fires when prospect requests demo or meeting link' },
  { id: 'EMAIL_FAILED', label: 'Email Delivery Failed', icon: '⚠️', desc: 'Fires on SMTP bounce or campaign email failure' },
];

const ACTION_TYPES = [
  { id: 'ADD_TAG', label: 'Add Tag to Lead', icon: '🏷️' },
  { id: 'CHANGE_LEAD_STATUS', label: 'Change Lead Status', icon: '📌' },
  { id: 'CREATE_TASK', label: 'Create Follow-up Task', icon: '✅' },
  { id: 'CREATE_DEAL', label: 'Create CRM Deal / Opportunity', icon: '💼' },
  { id: 'TRIGGER_N8N', label: 'Trigger n8n Workflow', icon: '⚡' },
  { id: 'SEND_WEBHOOK', label: 'Send Signed Webhook', icon: '🌐' },
];

export default function NewAutomationPage() {
  const router = useRouter();
  const [name, setName] = useState('Interested Reply to CRM Opportunity');
  const [description, setDescription] = useState('Auto-qualify interested replies, create deal opportunity, and dispatch webhook');
  const [triggerType, setTriggerType] = useState('INTERESTED_REPLY');
  const [conditionField, setConditionField] = useState('lead_score');
  const [conditionOperator, setConditionOperator] = useState('>=');
  const [conditionValue, setConditionValue] = useState('80');

  const [steps, setSteps] = useState<any[]>([
    { id: '1', position: 1, type: 'CREATE_DEAL', config: { title: 'New Opportunity', amount: 5000, stage: 'LEAD' } },
    { id: '2', position: 2, type: 'CREATE_TASK', config: { title: 'Follow-up with Interested Lead', priority: 'HIGH' } },
    { id: '3', position: 3, type: 'SEND_WEBHOOK', config: { url: 'https://customer-system.example/webhook', secret: 'whsec_demo123' } },
  ]);

  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<any>(null);
  const [saving, setSaving] = useState(false);

  function handleAddStep(actionTypeId: string) {
    const newStep = {
      id: String(Date.now()),
      position: steps.length + 1,
      type: actionTypeId,
      config: actionTypeId === 'ADD_TAG' ? { tag_name: 'Hot Lead' } : { title: `Step ${steps.length + 1} Action` },
    };
    setSteps([...steps, newStep]);
  }

  function handleRemoveStep(index: number) {
    setSteps(steps.filter((_, idx) => idx !== index));
  }

  function handleMoveStep(index: number, direction: 'UP' | 'DOWN') {
    const newSteps = [...steps];
    const targetIdx = direction === 'UP' ? index - 1 : index + 1;
    if (targetIdx < 0 || targetIdx >= newSteps.length) return;
    const temp = newSteps[index];
    newSteps[index] = newSteps[targetIdx];
    newSteps[targetIdx] = temp;
    setSteps(newSteps.map((s, idx) => ({ ...s, position: idx + 1 })));
  }

  function applyTemplate(tpl: 'HOT_LEAD' | 'INTERESTED_REPLY' | 'MEETING') {
    if (tpl === 'HOT_LEAD') {
      setName('Hot Lead Automated Follow-up');
      setDescription('Tag high scoring qualified leads and create urgent task');
      setTriggerType('LEAD_QUALIFIED');
      setConditionField('lead_score');
      setConditionOperator('>=');
      setConditionValue('85');
      setSteps([
        { id: '1', position: 1, type: 'ADD_TAG', config: { tag_name: 'Hot Lead' } },
        { id: '2', position: 2, type: 'CREATE_TASK', config: { title: 'Urgent: Call High Score Lead', priority: 'HIGH' } },
      ]);
    } else if (tpl === 'INTERESTED_REPLY') {
      setName('Interested Reply CRM Workflow');
      setDescription('Create deal opportunity and notify webhook on positive reply');
      setTriggerType('INTERESTED_REPLY');
      setConditionField('reply_classification');
      setConditionOperator('==');
      setConditionValue('INTERESTED');
      setSteps([
        { id: '1', position: 1, type: 'CREATE_DEAL', config: { title: 'Opportunity from Reply', amount: 10000 } },
        { id: '2', position: 2, type: 'TRIGGER_N8N', config: { webhook_path: 'outreach-interested' } },
      ]);
    }
  }

  async function handleDryRunTest() {
    setTesting(true);
    setTestResult(null);
    try {
      const wsId = await resolveActiveWorkspaceId();
      if (!wsId) throw new Error('Workspace not resolved');
      const res = await dryRunTestAutomation(wsId, {
        trigger_type: triggerType,
        conditions: [{ field: conditionField, operator: conditionOperator, value: conditionValue }],
        steps,
        sample_event: { lead_score: 90, reply_classification: 'INTERESTED' },
      });
      setTestResult(res);
    } catch (err: unknown) {
      setTestResult({
        success: false,
        trigger_matched: false,
        message: err instanceof Error ? err.message : 'Dry-run simulation failed.',
      });
    } finally {
      setTesting(false);
    }
  }

  async function handleSaveAutomation(status: 'DRAFT' | 'ACTIVE') {
    setSaving(true);
    try {
      const wsId = await resolveActiveWorkspaceId();
      if (!wsId) {
        throw new Error('Workspace not resolved. Please reload and try again.');
      }
      await createAutomation({
        workspace_id: wsId,
        name,
        description,
        status,
        trigger_type: triggerType,
        trigger_config: {
          conditions: [
            { field: conditionField, operator: conditionOperator, value: conditionValue },
          ],
        },
        steps,
      });
      router.push('/automations');
    } catch (err: unknown) {
      alert(`Failed to save automation: ${err instanceof Error ? err.message : 'Unknown error'}`);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6 max-w-5xl mx-auto pb-12">
      {/* Top Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/automations" className="hover:text-white">Automations</Link>
              <span>/</span>
              <span className="text-opai-purple">Visual Builder</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Visual Automation Builder
            </h2>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => handleSaveAutomation('DRAFT')}
              disabled={saving}
              className="px-4 py-2 rounded-xl bg-background-6 text-white font-ibm-plex-mono text-tagline-3 border border-stroke-1/20 hover:bg-background-5"
            >
              Save Draft
            </button>
            <button
              onClick={() => handleSaveAutomation('ACTIVE')}
              disabled={saving}
              className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 cursor-pointer"
            >
              🚀 Activate Workflow
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Starter Templates */}
      <RevealAnimation delay={0.08}>
        <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
          <span className="font-ibm-plex-mono text-tagline-4 text-white/50 uppercase tracking-wider">
            ⚡ Quick Starter Templates:
          </span>
          <div className="flex flex-wrap gap-2 pt-1">
            <button
              onClick={() => applyTemplate('HOT_LEAD')}
              className="px-3 py-1.5 rounded-lg bg-background-5 border border-stroke-1/15 text-tagline-4 font-ibm-plex-mono text-white hover:border-opai-purple transition-all"
            >
              🔥 Hot Lead Auto-Task
            </button>
            <button
              onClick={() => applyTemplate('INTERESTED_REPLY')}
              className="px-3 py-1.5 rounded-lg bg-background-5 border border-stroke-1/15 text-tagline-4 font-ibm-plex-mono text-white hover:border-opai-purple transition-all"
            >
              📬 Interested Reply CRM Pipeline
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Name & Description */}
      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div>
            <label className="block text-tagline-3 font-ibm-plex-mono text-white/80 mb-1.5">
              Workflow Name
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-4 py-2.5 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-inter-tight focus:outline-none focus:border-opai-purple"
            />
          </div>
          <div>
            <label className="block text-tagline-3 font-ibm-plex-mono text-white/80 mb-1.5">
              Description
            </label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="w-full px-4 py-2.5 rounded-xl bg-background-6 border border-stroke-1/15 text-white/80 font-inter-tight focus:outline-none focus:border-opai-purple"
            />
          </div>
        </div>
      </RevealAnimation>

      {/* STEP 1: TRIGGER */}
      <RevealAnimation delay={0.12}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex items-center gap-3 border-b border-stroke-1/10 pb-3">
            <span className="font-ibm-plex-mono text-tagline-3 bg-opai-cyan/20 text-opai-cyan px-2.5 py-0.5 rounded-md font-bold">
              1. WHEN
            </span>
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">
              Event Trigger
            </h3>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {TRIGGER_OPTIONS.map((trig) => (
              <div
                key={trig.id}
                onClick={() => setTriggerType(trig.id)}
                className={`p-4 rounded-xl border cursor-pointer transition-all flex items-start gap-3 ${
                  triggerType === trig.id
                    ? 'bg-opai-purple/15 border-opai-purple text-white'
                    : 'bg-background-6 border-stroke-1/10 text-white/70 hover:border-stroke-1/30'
                }`}
              >
                <span className="text-2xl">{trig.icon}</span>
                <div>
                  <h4 className="font-inter-tight font-bold text-white text-tagline-3">{trig.label}</h4>
                  <p className="font-inter-tight text-tagline-4 text-white/50">{trig.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </RevealAnimation>

      {/* STEP 2: CONDITION */}
      <RevealAnimation delay={0.14}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex items-center gap-3 border-b border-stroke-1/10 pb-3">
            <span className="font-ibm-plex-mono text-tagline-3 bg-opai-orange/20 text-opai-orange px-2.5 py-0.5 rounded-md font-bold">
              2. IF (Structured Condition)
            </span>
            <h3 className="font-inter-tight text-tagline-2 font-bold text-white">
              Evaluation Filter Rule
            </h3>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-tagline-4 font-ibm-plex-mono text-white/60 mb-1">Field</label>
              <select
                value={conditionField}
                onChange={(e) => setConditionField(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3"
              >
                <option value="lead_score">Lead Score</option>
                <option value="reply_classification">Reply Classification</option>
                <option value="lead_status">Lead Status</option>
                <option value="company_industry">Company Industry</option>
              </select>
            </div>
            <div>
              <label className="block text-tagline-4 font-ibm-plex-mono text-white/60 mb-1">Operator</label>
              <select
                value={conditionOperator}
                onChange={(e) => setConditionOperator(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3"
              >
                <option value=">=">&gt;= (Greater or Equal)</option>
                <option value="==">== (Exact Match)</option>
                <option value="!=">!= (Not Equal)</option>
                <option value="contains">Contains</option>
              </select>
            </div>
            <div>
              <label className="block text-tagline-4 font-ibm-plex-mono text-white/60 mb-1">Value</label>
              <input
                type="text"
                value={conditionValue}
                onChange={(e) => setConditionValue(e.target.value)}
                className="w-full px-3 py-2 rounded-xl bg-background-6 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3"
              />
            </div>
          </div>
        </div>
      </RevealAnimation>

      {/* STEP 3: ACTION STEPS CHAIN */}
      <RevealAnimation delay={0.16}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
            <div className="flex items-center gap-3">
              <span className="font-ibm-plex-mono text-tagline-3 bg-opai-green/20 text-opai-green px-2.5 py-0.5 rounded-md font-bold">
                3. THEN (Action Steps Chain)
              </span>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">
                Executed Action Sequence
              </h3>
            </div>
          </div>

          {/* Current Steps List */}
          <div className="space-y-3">
            {steps.map((st, idx) => (
              <div
                key={st.id}
                className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <div className="flex items-center gap-3">
                  <span className="font-ibm-plex-mono text-tagline-3 font-bold text-opai-purple">
                    Step {idx + 1}:
                  </span>
                  <span className="font-ibm-plex-mono text-tagline-3 bg-background-5 px-3 py-1 rounded-lg text-white border border-stroke-1/10">
                    {st.type}
                  </span>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleMoveStep(idx, 'UP')}
                    disabled={idx === 0}
                    className="p-1.5 rounded bg-background-5 text-white/60 hover:text-white disabled:opacity-30"
                  >
                    ▲
                  </button>
                  <button
                    onClick={() => handleMoveStep(idx, 'DOWN')}
                    disabled={idx === steps.length - 1}
                    className="p-1.5 rounded bg-background-5 text-white/60 hover:text-white disabled:opacity-30"
                  >
                    ▼
                  </button>
                  <button
                    onClick={() => handleRemoveStep(idx)}
                    className="p-1.5 rounded bg-red-500/20 text-red-400 hover:bg-red-500/30"
                  >
                    ✕
                  </button>
                </div>
              </div>
            ))}
          </div>

          {/* Add Action Buttons */}
          <div className="pt-2">
            <span className="block text-tagline-4 font-ibm-plex-mono text-white/40 mb-2">
              + Add Step Action to Chain:
            </span>
            <div className="flex flex-wrap gap-2">
              {ACTION_TYPES.map((act) => (
                <button
                  key={act.id}
                  onClick={() => handleAddStep(act.id)}
                  className="px-3 py-1.5 rounded-lg bg-background-6 border border-stroke-1/15 text-tagline-4 font-ibm-plex-mono text-white/80 hover:text-white hover:border-opai-purple transition-all flex items-center gap-1.5"
                >
                  <span>{act.icon}</span>
                  <span>{act.label}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </RevealAnimation>

      {/* DRY RUN TEST SECTION */}
      <RevealAnimation delay={0.18}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-inter-tight text-tagline-2 font-bold text-white">
                Test Automation (Dry Run)
              </h3>
              <p className="font-inter-tight text-tagline-4 text-white/50">
                Simulate execution against sample workspace data without invoking external webhooks or side-effects.
              </p>
            </div>
            <button
              onClick={handleDryRunTest}
              disabled={testing}
              className="px-4 py-2 rounded-xl bg-opai-cyan/20 text-opai-cyan border border-opai-cyan/30 font-ibm-plex-mono text-tagline-3 hover:bg-opai-cyan/30"
            >
              {testing ? 'Simulating...' : '🧪 Run Test Simulation'}
            </button>
          </div>

          {testResult && (
            <div className="p-4 rounded-xl bg-background-6 border border-opai-green/30 space-y-2 font-ibm-plex-mono text-tagline-4">
              <div className="text-opai-green font-bold">✓ DRY RUN SIMULATION SUCCESSFUL</div>
              <div className="text-white/80">{testResult.conditions_evaluated}</div>
              <div className="space-y-1 text-white/60 pt-1">
                {testResult.steps_executed.map((st: string, idx: number) => (
                  <div key={idx}>{st}</div>
                ))}
              </div>
            </div>
          )}
        </div>
      </RevealAnimation>
    </div>
  );
}
