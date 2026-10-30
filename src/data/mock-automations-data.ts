export interface AutomationAction {
  type: 'webhook' | 'email' | 'crm_update' | 'slack_notify' | 'enrich' | 'score' | 'tag';
  label: string;
}

export interface AutomationRun {
  id: string;
  status: 'success' | 'failed' | 'running';
  timestamp: string;
  duration: string;
  recordsProcessed: number;
}

export interface Automation {
  id: string;
  name: string;
  description: string;
  trigger: string;
  triggerIcon: string;
  status: 'Active' | 'Paused' | 'Draft';
  actions: AutomationAction[];
  lastRun: string;
  runsCount: number;
  successRate: number;
  avgDuration: string;
  n8nWorkflowId: string;
  recentRuns: AutomationRun[];
}

export const MOCK_AUTOMATIONS: Automation[] = [];
