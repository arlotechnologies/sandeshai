'use client';

import { use, useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { CampaignDetail, getCampaign, pauseCampaign, previewCampaignEmail, startCampaign } from '@/src/lib/api/campaigns';
import { getLeads } from '@/src/lib/api/leads';
import { useToast } from '@/src/context/ToastContext';

export default function CampaignDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const campaignId = resolvedParams.id;
  const toast = useToast();
  const [campaign, setCampaign] = useState<CampaignDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [toggling, setToggling] = useState(false);

  // Preview Modal
  const [showPreviewModal, setShowPreviewModal] = useState(false);
  const [previewData, setPreviewData] = useState<any>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  useEffect(() => {
    fetchCampaign();
  }, [campaignId]);

  async function fetchCampaign() {
    setLoading(true);
    try {
      const data = await getCampaign(campaignId);
      setCampaign(data);
    } catch {
      setCampaign(null);
    } finally {
      setLoading(false);
    }
  }

  async function handleToggleStatus() {
    if (!campaign) return;
    setToggling(true);
    try {
      if (campaign.status === 'ACTIVE') {
        await pauseCampaign(campaign.id);
        setCampaign((prev: any) => ({ ...prev, status: 'PAUSED' }));
      } else {
        await startCampaign(campaign.id);
        setCampaign((prev: any) => ({ ...prev, status: 'ACTIVE' }));
      }
    } catch (e: unknown) {
      toast.error('Status toggle failed', e instanceof Error ? e.message : 'Error');
    } finally {
      setToggling(false);
    }
  }

  async function handleLoadPreview() {
    setLoadingPreview(true);
    setShowPreviewModal(true);
    try {
      const wsId = campaign?.workspace_id;
      const leadsRes = wsId ? await getLeads(wsId, { page: 1, page_size: 1 }).catch(() => ({ items: [] })) : { items: [] };
      const firstLead = leadsRes.items?.[0];
      if (!firstLead) {
        setPreviewData({
          to: 'No leads in workspace yet',
          lead_name: '—',
          company_name: '—',
          subject: campaign?.sequence?.steps?.[0]?.subject_template || 'No subject template',
          body: campaign?.sequence?.steps?.[0]?.body_template || 'Add a lead to preview merged template variables.',
        });
        return;
      }
      const prev = await previewCampaignEmail(campaignId, firstLead.id);
      setPreviewData(prev);
    } catch (err: unknown) {
      toast.error('Preview failed', err instanceof Error ? err.message : 'Could not render preview.');
      setPreviewData(null);
    } finally {
      setLoadingPreview(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <div className="h-6 w-32 bg-white/10 rounded-lg animate-pulse" />
        <CardSkeleton />
        <CardSkeleton />
      </div>
    );
  }

  if (!campaign) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <Link
          href="/campaigns"
          className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
        >
          ← Back to Campaigns
        </Link>
        <EmptyState
          icon="🚀"
          title="Campaign Not Found"
          description="The requested campaign could not be found in your active workspace."
          action={{ label: 'Return to Campaigns Directory', href: '/campaigns' }}
        />
      </div>
    );
  }

  const steps = campaign.sequence?.steps || [];
  const activities = campaign.activities || [];
  const recipientsCount = campaign.recipients_count || 0;
  const sentCount = campaign.sent_count || 0;
  const repliesCount = campaign.replies_count || 0;

  return (
    <div className="space-y-8 max-w-7xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation>
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
                {campaign.name}
              </h1>
              <span className={`font-ibm-plex-mono text-tagline-4 px-3 py-1 rounded-lg border uppercase ${
                campaign.status === 'ACTIVE'
                  ? 'bg-opai-green/15 text-opai-green border-opai-green/30'
                  : 'bg-yellow-500/15 text-yellow-400 border-yellow-500/30'
              }`}>
                {campaign.status}
              </span>
            </div>
            {campaign.description && (
              <p className="font-inter-tight text-tagline-3 text-white/60 mt-1">{campaign.description}</p>
            )}
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleLoadPreview}
              className="px-4 py-2.5 rounded-xl bg-background-5 border border-stroke-1/20 text-white font-ibm-plex-mono text-tagline-3 cursor-pointer hover:bg-background-4"
            >
              👁️ Preview Email
            </button>
            <button
              onClick={handleToggleStatus}
              disabled={toggling}
              className={`px-6 py-2.5 rounded-xl font-ibm-plex-mono text-tagline-3 font-semibold transition-all cursor-pointer ${
                campaign.status === 'ACTIVE'
                  ? 'bg-yellow-500 text-black hover:bg-yellow-400'
                  : 'bg-opai-green text-black hover:bg-opai-green/90'
              }`}
            >
              {toggling ? 'Processing...' : campaign.status === 'ACTIVE' ? '⏸ Pause Campaign' : '▶ Start Campaign'}
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Metrics Row */}
      <RevealAnimation delay={0.06} instant>
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-5 gap-4 font-ibm-plex-mono">
          {[
            { label: 'Total Audience', val: recipientsCount, color: 'text-white' },
            { label: 'Pending Delivery', val: Math.max(0, recipientsCount - sentCount), color: 'text-white/70' },
            { label: 'Emails Sent', val: sentCount, color: 'text-opai-purple' },
            { label: 'Replies Received', val: repliesCount, color: 'text-opai-green' },
            { label: 'Daily Throttle', val: campaign.daily_limit || 50, color: 'text-opai-cyan' },
          ].map((m) => (
            <div key={m.label} className="p-4 rounded-xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="text-tagline-4 text-white/40 block">{m.label}</span>
              <span className={`text-2.5xl font-normal font-instrument-serif ${m.color}`}>{m.val}</span>
            </div>
          ))}
        </div>
      </RevealAnimation>

      {/* Sequence Timeline & Activity Feed */}
      <RevealAnimation delay={0.1} instant>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {/* Sequence Steps */}
          <div className="md:col-span-2 space-y-4">
            <h3 className="font-instrument-serif text-2xl text-white font-normal">Sequence Workflow Steps</h3>
            {steps.length === 0 ? (
              <div className="p-8 rounded-2xl border border-stroke-1/10 bg-background-5 text-center text-white/40 font-inter-tight text-tagline-3">
                No sequence steps configured for this campaign.
              </div>
            ) : (
              <div className="space-y-3">
                {steps.map((st, i) => (
                  <div key={st.id || i} className="p-5 rounded-xl bg-background-5 border border-stroke-1/10 space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="font-ibm-plex-mono text-xs text-opai-purple font-semibold">
                        Step {i + 1} — {st.step_type}
                      </span>
                      {st.delay_days && (
                        <span className="font-ibm-plex-mono text-xs text-white/40">Delay: {st.delay_days} days</span>
                      )}
                    </div>
                    {st.subject_template && (
                      <p className="font-inter-tight text-tagline-3 text-white font-medium">&quot;{st.subject_template}&quot;</p>
                    )}
                    {st.body_template && (
                      <p className="font-inter-tight text-tagline-4 text-white/70 line-clamp-2 whitespace-pre-wrap">
                        {st.body_template}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Activity Feed */}
          <div className="space-y-4">
            <h3 className="font-instrument-serif text-2xl text-white font-normal">Live Activity Log</h3>
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-5 space-y-3 max-h-96 overflow-y-auto">
              {activities.length === 0 ? (
                <p className="text-center text-white/40 font-inter-tight text-tagline-3 py-6">
                  No activities recorded yet.
                </p>
              ) : (
                activities.map((a) => (
                  <div key={a.id} className="p-3 rounded-xl bg-background-6 border border-stroke-1/5 space-y-1">
                    <div className="flex justify-between items-center text-[10px] font-ibm-plex-mono text-white/40">
                      <span className="text-opai-cyan">{a.type}</span>
                      <span>{new Date(a.created_at).toLocaleTimeString()}</span>
                    </div>
                    <p className="font-inter-tight text-tagline-4 text-white/80">{a.description}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </RevealAnimation>

      {/* Preview Modal */}
      {showPreviewModal && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
          <div className="bg-background-6 border border-stroke-1/10 rounded-2xl max-w-xl w-full p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
              <h3 className="font-instrument-serif text-2xl text-white">Campaign Email Preview</h3>
              <button onClick={() => setShowPreviewModal(false)} className="text-white/40 hover:text-white font-ibm-plex-mono text-xl cursor-pointer">
                ✕
              </button>
            </div>

            {loadingPreview ? (
              <div className="p-8 text-center text-white/50 font-ibm-plex-mono">Rendering personalized template...</div>
            ) : previewData ? (
              <div className="space-y-3 font-inter-tight text-tagline-3">
                <div className="p-3 rounded-xl bg-background-5 border border-stroke-1/10">
                  <span className="font-ibm-plex-mono text-xs text-white/40 block">To:</span>
                  <span className="text-white">{previewData.to}</span>
                </div>
                <div className="p-3 rounded-xl bg-background-5 border border-stroke-1/10">
                  <span className="font-ibm-plex-mono text-xs text-white/40 block">Subject:</span>
                  <span className="text-white font-medium">{previewData.subject}</span>
                </div>
                <div className="p-3 rounded-xl bg-background-5 border border-stroke-1/10">
                  <span className="font-ibm-plex-mono text-xs text-white/40 block mb-1">Body:</span>
                  <p className="text-white/80 whitespace-pre-wrap">{previewData.body}</p>
                </div>
              </div>
            ) : null}
          </div>
        </div>
      )}
    </div>
  );
}
