export interface SequenceStep {
  stepNumber: number;
  type: 'email' | 'delay' | 'condition' | 'linkedin' | 'task';
  label: string;
  delayDays?: number;
  subject?: string;
  bodyPreview?: string;
}

export interface Sequence {
  id: string;
  name: string;
  status: 'Active' | 'Paused' | 'Draft';
  stepsCount: number;
  steps: SequenceStep[];
  totalEnrolled: number;
  activeLeads: number;
  openedCount: number;
  repliedCount: number;
  bouncedCount: number;
  interestedCount: number;
  createdAt: string;
  lastUpdated: string;
  aiModel: string;
}

export const MOCK_SEQUENCES: Sequence[] = [];
