'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import DataTable, { Column } from '@/src/components/app/data-table/data-table';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { getLeads, createLead, Lead as ApiLead, batchAnalyzeLeads } from '@/src/lib/api/leads';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import { SparklesIcon, TargetIcon, PlusIcon, RefreshCwIcon } from '@/src/components/shared/icons/untitled-icons';

interface LeadRow {
  id: string;
  name: string;
  email: string;
  title: string;
  company: string;
  location: string;
  score: number;
  status: string;
  campaign: string;
  lastActivity: string;
  avatarBg: string;
}

export default function LeadsPage() {
  const router = useRouter();
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');
  const [leadsList, setLeadsList] = useState<LeadRow[]>([]);
  const [selectedRows, setSelectedRows] = useState<(LeadRow & Record<string, unknown>)[]>([]);
  const [loading, setLoading] = useState(true);
  const [analyzingBatch, setAnalyzingBatch] = useState(false);
  const [batchProgress, setBatchProgress] = useState<{ total: number; done: number } | null>(null);

  // Modal State
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [newLead, setNewLead] = useState({
    name: '',
    email: '',
    title: '',
    company: '',
    campaign: 'General Outreach',
    score: 80,
  });

  const loadData = async () => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) {
        setLeadsList([]);
        return;
      }
      const res = await getLeads(wsId);
      const mapped: LeadRow[] = (res.items || []).map((l: ApiLead) => ({
        id: l.id,
        name: l.full_name || `${l.first_name || ''} ${l.last_name || ''}`.trim() || (l.email ? l.email.split('@')[0] : 'Prospect'),
        email: l.email || '',
        title: l.job_title || 'Decision Maker',
        company: l.company_name || 'Organization',
        location: l.location || l.country || 'Global',
        score: Number((l as ApiLead & { ai_score?: number }).ai_score ?? (l.metadata_json?.ai_score as number) ?? 0),
        status: l.status || 'NEW',
        campaign: l.source || 'MANUAL',
        lastActivity: l.last_contacted_at ? new Date(l.last_contacted_at).toLocaleDateString() : 'New',
        avatarBg: 'from-opai-purple to-opai-cyan',
      }));
      setLeadsList(mapped);
    } catch (err) {
      console.error('Error loading leads:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const columns: Column<LeadRow & Record<string, unknown>>[] = [
    {
      key: 'name',
      label: 'Lead Name',
      sortable: true,
      render: (row) => (
        <div className="flex items-center gap-3">
          <div className={`size-8 rounded-full bg-linear-to-tr ${row.avatarBg} flex items-center justify-center font-bold text-xs text-white shrink-0`}>
            {row.name[0]}
          </div>
          <div className="flex flex-col overflow-hidden">
            <span className="font-inter-tight font-medium text-white group-hover:text-opai-purple transition-colors truncate">
              {row.name}
            </span>
            <span className="font-ibm-plex-mono text-[10px] text-white/40 truncate">{row.email}</span>
          </div>
        </div>
      ),
    },
    {
      key: 'title',
      label: 'Title & Company',
      sortable: true,
      render: (row) => (
        <div className="flex flex-col">
          <span className="font-inter-tight text-white/90 truncate">{row.title}</span>
          <span className="font-ibm-plex-mono text-[10px] text-white/40 truncate">{row.company}</span>
        </div>
      ),
    },
    {
      key: 'score',
      label: 'Fit Score',
      sortable: true,
      render: (row) => (
        <span className="font-ibm-plex-mono text-[11px] font-bold text-opai-green">
          {row.score}/100
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (row) => (
        <span className="px-2.5 py-0.5 rounded-full text-[10px] font-ibm-plex-mono uppercase bg-white/5 border border-white/10 text-white">
          {row.status}
        </span>
      ),
    },
    {
      key: 'lastActivity',
      label: 'Last Active',
      sortable: true,
      render: (row) => (
        <span className="font-ibm-plex-mono text-[10px] text-white/40">{row.lastActivity}</span>
      ),
    },
  ];

  const handleCreateLead = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newLead.email.trim()) return;

    try {
      const parts = newLead.name.trim().split(' ');
      const firstName = parts[0] || 'Lead';
      const lastName = parts.slice(1).join(' ') || '';

      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (!wsId) {
        toast.error('No active workspace', 'Please complete workspace setup first.');
        return;
      }
      await createLead({
        workspace_id: wsId,
        first_name: firstName,
        last_name: lastName,
        email: newLead.email.trim(),
        job_title: newLead.title.trim() || undefined,
        quick_company_name: newLead.company.trim() || undefined,
        status: 'NEW',
      });

      setIsAddModalOpen(false);
      setNewLead({ name: '', email: '', title: '', company: '', campaign: 'General Outreach', score: 80 });
      toast.success('Lead added', newLead.email.trim());
      await loadData();
    } catch (err: any) {
      toast.error('Failed to create lead', err?.message || String(err));
    }
  };

  return (
    <div className="space-y-6 max-w-7xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Prospect Directory
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              {leadsList.length} verified B2B leads enrolled in your workspace outreach pipeline.
            </p>
          </div>

          <div className="flex items-center gap-3">
            <Link
              href="/leads/import"
              className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-white/80 hover:text-white font-ibm-plex-mono text-xs transition-all"
            >
              Import CSV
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
              onClick={() => setIsAddModalOpen(true)}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-opai-green text-black font-inter-tight text-tagline-3 font-semibold hover:bg-opai-green/90 transition-all shadow-md active:scale-95 cursor-pointer"
            >
              <PlusIcon className="size-4" />
              <span>Add Lead</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Table / Empty State */}
      <RevealAnimation delay={0.05} instant>
        {leadsList.length === 0 && !loading ? (
          <EmptyState
            icon={<TargetIcon className="size-6" />}
            title="No Leads Found"
            description="Add target prospects manually or upload a CSV file to begin automated personalization and outreach."
            actionText="Add First Lead"
            onAction={() => setIsAddModalOpen(true)}
          />
        ) : (
          <DataTable
            data={leadsList as (LeadRow & Record<string, unknown>)[]}
            columns={columns}
            onRowClick={(row) => router.push(`/leads/${row.id}`)}
          />
        )}
      </RevealAnimation>

      {/* Add Lead Modal */}
      {isAddModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-lg rounded-3xl border border-stroke-1/20 bg-background-5 p-7 space-y-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="font-instrument-serif text-2xl text-white font-normal">
                Add New Prospect
              </h3>
              <button
                type="button"
                onClick={() => setIsAddModalOpen(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-sm"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateLead} className="space-y-4 font-inter-tight text-tagline-3">
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-white/80 font-medium mb-1">Full Name</label>
                  <input
                    type="text"
                    required
                    placeholder="Sarah Jenkins"
                    value={newLead.name}
                    onChange={(e) => setNewLead({ ...newLead, name: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                  />
                </div>
                <div>
                  <label className="block text-white/80 font-medium mb-1">Email Address</label>
                  <input
                    type="email"
                    required
                    placeholder="sarah@example.com"
                    value={newLead.email}
                    onChange={(e) => setNewLead({ ...newLead, email: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                  />
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-white/80 font-medium mb-1">Job Title</label>
                  <input
                    type="text"
                    placeholder="VP of Growth"
                    value={newLead.title}
                    onChange={(e) => setNewLead({ ...newLead, title: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                  />
                </div>
                <div>
                  <label className="block text-white/80 font-medium mb-1">Company Name</label>
                  <input
                    type="text"
                    placeholder="CloudScale Inc"
                    value={newLead.company}
                    onChange={(e) => setNewLead({ ...newLead, company: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end gap-3 pt-4 border-t border-white/10">
                <button
                  type="button"
                  onClick={() => setIsAddModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-white/60 hover:text-white font-medium"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2.5 rounded-xl bg-opai-green text-black font-semibold hover:bg-opai-green/90 transition-all"
                >
                  Save Prospect
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
