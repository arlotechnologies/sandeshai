'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { StatCardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { getCampaigns, createCampaign, Campaign } from '@/src/lib/api/campaigns';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import {
  SendIcon,
  MailIcon,
  MessageSquareIcon,
  ZapIcon,
  PlusIcon,
  RefreshCwIcon,
} from '@/src/components/shared/icons/untitled-icons';

const STATUS_STYLES: Record<string, string> = {
  ACTIVE: 'bg-opai-green/15 text-opai-green border border-opai-green/30',
  Active: 'bg-opai-green/15 text-opai-green border border-opai-green/30',
  PAUSED: 'bg-opai-orange/15 text-opai-orange border border-opai-orange/30',
  Paused: 'bg-opai-orange/15 text-opai-orange border border-opai-orange/30',
  COMPLETED: 'bg-opai-cyan/15 text-opai-cyan border border-opai-cyan/30',
  Completed: 'bg-opai-cyan/15 text-opai-cyan border border-opai-cyan/30',
  DRAFT: 'bg-white/5 text-white/50 border border-stroke-1/10',
  Draft: 'bg-white/5 text-white/50 border border-stroke-1/10',
  SCHEDULED: 'bg-opai-blue/15 text-opai-blue border border-opai-blue/30',
  Scheduled: 'bg-opai-blue/15 text-opai-blue border border-opai-blue/30',
};

export default function CampaignsPage() {
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [name, setName] = useState('');
  const [description, setDescription] = useState('');
  const [dailyLimit, setDailyLimit] = useState('50');
  const [creating, setCreating] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) {
        setCampaigns([]);
        return;
      }
      const data = await getCampaigns(wsId);
      setCampaigns(data || []);
    } catch (err) {
      console.error('Error loading campaigns:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const activeCampaigns = campaigns.filter((c) => c.status.toUpperCase() === 'ACTIVE').length;
  const totalSent = campaigns.reduce((sum, c) => sum + (c.sent_count || 0), 0);
  const totalReplied = campaigns.reduce((sum, c) => sum + (c.replies_count || 0), 0);
  const totalInterested = campaigns.reduce((sum, c) => sum + (c.interested_count || 0), 0);

  const handleCreateCampaign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;

    try {
      setCreating(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (!wsId) {
        toast.error('No active workspace', 'Please complete workspace setup first.');
        return;
      }
      await createCampaign({
        workspace_id: wsId,
        name: name.trim(),
        description: description.trim() || undefined,
        daily_limit: parseInt(dailyLimit) || 50,
      });
      setShowModal(false);
      setName('');
      setDescription('');
      toast.success('Campaign created', name.trim());
      await loadData();
    } catch (err: any) {
      toast.error('Failed to create campaign', err?.message || String(err));
    } finally {
      setCreating(false);
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Outreach Campaigns
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Manage multi-step email sequences, track deliverability, and convert prospects.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/campaigns/new"
              className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-white/80 hover:text-white font-ibm-plex-mono text-xs transition-all"
            >
              Campaign Wizard →
            </Link>
            <button
              type="button"
              onClick={loadData}
              className="p-2.5 rounded-xl bg-white/5 border border-white/10 text-white/70 hover:text-white transition-all cursor-pointer"
            >
              <RefreshCwIcon className="size-4" />
            </button>
            <button
              type="button"
              onClick={() => setShowModal(true)}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 cursor-pointer"
            >
              <PlusIcon className="size-4" />
              <span>Create Campaign</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* KPI Stats */}
      {loading ? (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <StatCardSkeleton key={i} />
          ))}
        </div>
      ) : (
        <RevealAnimation delay={0.06} instant>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Active Campaigns</span>
              <div className="font-instrument-serif text-3xl text-white font-normal">{activeCampaigns}</div>
              <span className="font-ibm-plex-mono text-[10px] text-white/40 block">
                {campaigns.length} total
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Total Dispatched</span>
              <div className="font-instrument-serif text-3xl text-white font-normal">{totalSent}</div>
              <span className="font-ibm-plex-mono text-[10px] text-opai-cyan block">
                Verified delivery
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Replies Received</span>
              <div className="font-instrument-serif text-3xl text-white font-normal">{totalReplied}</div>
              <span className="font-ibm-plex-mono text-[10px] text-opai-green block">
                {totalSent > 0 ? `${((totalReplied / totalSent) * 100).toFixed(1)}% reply rate` : '0%'}
              </span>
            </div>

            <div className="p-5 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-1">
              <span className="font-inter-tight text-tagline-4 text-white/60">Interested Prospects</span>
              <div className="font-instrument-serif text-3xl text-white font-normal">{totalInterested}</div>
              <span className="font-ibm-plex-mono text-[10px] text-opai-lemon block">
                Qualified pipeline
              </span>
            </div>
          </div>
        </RevealAnimation>
      )}

      {/* Campaigns Grid */}
      <RevealAnimation delay={0.1} instant>
        {campaigns.length === 0 && !loading ? (
          <EmptyState
            icon={<SendIcon className="size-6" />}
            title="No Campaigns Yet"
            description="Create your first outbound campaign to automate multi-step email sequences, track replies, and book meetings."
            actionText="Create First Campaign"
            onAction={() => setShowModal(true)}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {campaigns.map((camp) => (
              <div
                key={camp.id}
                className="rounded-3xl border border-stroke-1/10 bg-background-5 p-6 space-y-5 hover:border-opai-purple/40 transition-all flex flex-col justify-between"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`font-ibm-plex-mono text-[10px] uppercase font-bold px-2.5 py-0.5 rounded-full ${
                        STATUS_STYLES[camp.status] || STATUS_STYLES.DRAFT
                      }`}
                    >
                      {camp.status}
                    </span>
                    <span className="font-ibm-plex-mono text-[11px] text-white/40">
                      {camp.created_at ? new Date(camp.created_at).toLocaleDateString() : ''}
                    </span>
                  </div>

                  <h3 className="font-instrument-serif text-2xl text-white font-normal">
                    {camp.name}
                  </h3>

                  {camp.description && (
                    <p className="font-inter-tight text-tagline-4 text-white/60 line-clamp-2">
                      {camp.description}
                    </p>
                  )}
                </div>

                <div className="pt-4 border-t border-white/5 space-y-3">
                  <div className="grid grid-cols-3 gap-2 text-center">
                    <div className="p-2 rounded-xl bg-white/[0.02]">
                      <span className="font-ibm-plex-mono text-[10px] text-white/40 block">Sent</span>
                      <span className="font-instrument-serif text-xl text-white font-normal">{camp.sent_count || 0}</span>
                    </div>
                    <div className="p-2 rounded-xl bg-white/[0.02]">
                      <span className="font-ibm-plex-mono text-[10px] text-white/40 block">Replies</span>
                      <span className="font-instrument-serif text-xl text-opai-green font-normal">{camp.replies_count || 0}</span>
                    </div>
                    <div className="p-2 rounded-xl bg-white/[0.02]">
                      <span className="font-ibm-plex-mono text-[10px] text-white/40 block">Interested</span>
                      <span className="font-instrument-serif text-xl text-opai-lemon font-normal">{camp.interested_count || 0}</span>
                    </div>
                  </div>

                  <Link
                    href={`/campaigns/${camp.id}`}
                    className="w-full py-2.5 rounded-xl bg-white/5 hover:bg-white/10 text-white font-inter-tight text-tagline-3 font-semibold transition-all flex items-center justify-center gap-1.5"
                  >
                    <span>Manage Campaign</span>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </RevealAnimation>

      {/* Create Campaign Modal */}
      {showModal && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-lg rounded-3xl border border-stroke-1/20 bg-background-5 p-7 space-y-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="font-instrument-serif text-2xl text-white font-normal">
                Create New Campaign
              </h3>
              <button
                type="button"
                onClick={() => setShowModal(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-sm"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateCampaign} className="space-y-4 font-inter-tight text-tagline-3">
              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Campaign Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Q3 Enterprise Decision Makers"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white placeholder-white/40 focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Description / Objective (Optional)</label>
                <textarea
                  rows={2}
                  placeholder="Targeting VP of Engineering & CTOs at Series A-C startups..."
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white placeholder-white/40 focus:outline-none focus:border-opai-purple resize-none"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Daily Send Limit</label>
                <input
                  type="number"
                  min="1"
                  max="500"
                  value={dailyLimit}
                  onChange={(e) => setDailyLimit(e.target.value)}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setShowModal(false)}
                  className="px-4 py-2 rounded-xl text-white/60 hover:text-white font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating || !name.trim()}
                  className="px-5 py-2.5 rounded-xl bg-opai-green text-black font-semibold hover:bg-opai-green/90 transition-all disabled:opacity-50"
                >
                  {creating ? 'Creating...' : 'Create Campaign'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
