export interface DailyVolume {
  day: string;
  sent: number;
  opened: number;
  replied: number;
}

export interface CampaignPerformance {
  name: string;
  sent: number;
  opened: number;
  replied: number;
  interested: number;
  openRate: number;
  replyRate: number;
}

export interface DeliverabilityMetric {
  label: string;
  value: number;
  total: number;
  color: string;
}

export interface SentimentBreakdown {
  label: string;
  count: number;
  percentage: number;
  color: string;
  bgColor: string;
}

export const WEEKLY_VOLUME: DailyVolume[] = [];
export const CAMPAIGN_PERFORMANCE: CampaignPerformance[] = [];
export const DELIVERABILITY_METRICS: DeliverabilityMetric[] = [];
export const REPLY_SENTIMENT: SentimentBreakdown[] = [];

export const SUMMARY_STATS = {
  totalEmailsSent: 0,
  deliveryRate: 100.0,
  avgOpenRate: 0.0,
  avgReplyRate: 0.0,
  meetingsBooked: 0,
  meetingsBookedTrend: 0.0,
  totalReplies: 0,
  repliesTrend: 0.0,
};
