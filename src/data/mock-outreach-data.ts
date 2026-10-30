export interface Lead {
  id: string;
  name: string;
  title: string;
  company: string;
  companyId: string;
  email: string;
  location: string;
  score: number;
  status: 'New' | 'Engaged' | 'Replied' | 'Unresponsive' | 'Opt-Out';
  campaign: string;
  lastActivity: string;
  avatarBg: string;
  phone?: string;
  linkedinUrl?: string;
  aiInsights?: string[];
}

export interface Company {
  id: string;
  name: string;
  domain: string;
  industry: string;
  size: string;
  location: string;
  totalLeads: number;
  intentScore: number;
  status: 'Target' | 'Contacted' | 'In Pipeline' | 'Customer';
  description: string;
  techStack: string[];
}

export interface ActivityItem {
  id: string;
  type: 'email_sent' | 'email_opened' | 'reply_received' | 'lead_imported' | 'meeting_booked';
  title: string;
  description: string;
  time: string;
  icon: string;
  badgeColor?: string;
}

export const MOCK_LEADS: Lead[] = [];
export const MOCK_COMPANIES: Company[] = [];
export const MOCK_ACTIVITIES: ActivityItem[] = [];
