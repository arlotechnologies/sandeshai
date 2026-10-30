export interface InboxMessage {
  id: string;
  from: 'lead' | 'user';
  body: string;
  timestamp: string;
}

export interface InboxThread {
  id: string;
  leadName: string;
  leadEmail: string;
  company: string;
  avatarBg: string;
  subject: string;
  lastMessage: string;
  sentiment: 'Positive' | 'Neutral' | 'Negative' | 'Question';
  timestamp: string;
  unread: boolean;
  campaign: string;
  messages: InboxMessage[];
}

export const SENTIMENT_CONFIG: Record<string, { color: string; bg: string; border: string; icon: string }> = {
  Positive: { color: 'text-opai-green', bg: 'bg-opai-green/15', border: 'border-opai-green/30', icon: '🟢' },
  Neutral: { color: 'text-opai-lemon', bg: 'bg-opai-lemon/15', border: 'border-opai-lemon/30', icon: '🟡' },
  Negative: { color: 'text-opai-red', bg: 'bg-opai-red/15', border: 'border-opai-red/30', icon: '🔴' },
  Question: { color: 'text-opai-cyan', bg: 'bg-opai-cyan/15', border: 'border-opai-cyan/30', icon: '🔵' },
};

export const MOCK_INBOX_THREADS: InboxThread[] = [];
