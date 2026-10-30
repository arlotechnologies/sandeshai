export interface SequenceStep {
  step: number;
  day: number;
  type: 'email' | 'wait' | 'condition';
  subject: string;
  preview: string;
  sentCount?: number;
  openRate?: number;
  replyRate?: number;
}

export interface MockCampaign {
  id: string;
  name: string;
  status: 'Draft' | 'Active' | 'Paused' | 'Completed';
  targetAudience: string;
  leadsCount: number;
  sentCount: number;
  openRate: number;
  replyRate: number;
  interestedCount: number;
  createdAt: string;
  updatedAt: string;
  sequencesCount: number;
  mailbox: string;
  dailyLimit: number;
  steps: SequenceStep[];
}

export interface DailyActivityPoint {
  date: string;
  sent: number;
  opened: number;
  replied: number;
}

export const MOCK_CAMPAIGNS: MockCampaign[] = [];
export const MOCK_DAILY_ACTIVITY: DailyActivityPoint[] = [];
