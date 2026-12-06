'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import DataTable, { Column } from '@/src/components/app/data-table/data-table';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { getCompanies, createCompany, Company as ApiCompany } from '@/src/lib/api/companies';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';
import { BuildingIcon, PlusIcon, RefreshCwIcon } from '@/src/components/shared/icons/untitled-icons';

interface CompanyRow {
  id: string;
  name: string;
  domain: string;
  industry: string;
  size: string;
  location: string;
  totalLeads: number;
  intentScore: number;
  status: string;
}

export default function CompaniesPage() {
  const router = useRouter();
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');
  const [companiesList, setCompaniesList] = useState<CompanyRow[]>([]);
  const [loading, setLoading] = useState(true);

  // Modal state
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [newCompany, setNewCompany] = useState({
    name: '',
    domain: '',
    industry: 'Enterprise Software',
    size: '50-200 employees',
    status: 'Target',
  });

  const loadData = async () => {
    try {
      setLoading(true);
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      setWorkspaceId(wsId);
      if (!wsId) {
        setCompaniesList([]);
        return;
      }
      const res = await getCompanies(wsId);
      const mapped: CompanyRow[] = (res.items || []).map((c: ApiCompany) => ({
        id: c.id,
        name: c.name,
        domain: c.domain || c.website || 'N/A',
        industry: c.industry || 'B2B Software',
        size: c.company_size || c.size || '50-200',
        location: c.location || c.country || 'Global',
        totalLeads: c.leads_count || 0,
        intentScore: 85,
        status: c.status || 'Target',
      }));
      setCompaniesList(mapped);
    } catch (err) {
      console.error('Error loading companies:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const columns: Column<CompanyRow & Record<string, unknown>>[] = [
    {
      key: 'name',
      label: 'Company Name',
      sortable: true,
      render: (row) => (
        <div className="flex items-center gap-3">
          <div className="size-9 rounded-xl bg-background-4 border border-stroke-1/10 flex items-center justify-center text-lg font-bold text-white shrink-0">
            🏢
          </div>
          <div className="flex flex-col overflow-hidden">
            <span className="font-inter-tight font-medium text-white group-hover:text-opai-purple transition-colors truncate">
              {row.name}
            </span>
            <span className="font-ibm-plex-mono text-[10px] text-white/40 truncate">
              {row.domain}
            </span>
          </div>
        </div>
      ),
    },
    {
      key: 'industry',
      label: 'Industry',
      sortable: true,
      render: (row) => (
        <span className="font-inter-tight text-white/80 truncate">{row.industry}</span>
      ),
    },
    {
      key: 'size',
      label: 'Company Size',
      sortable: true,
      render: (row) => (
        <span className="font-ibm-plex-mono text-[11px] text-white/60">{row.size}</span>
      ),
    },
    {
      key: 'location',
      label: 'Location',
      sortable: true,
      render: (row) => (
        <span className="font-inter-tight text-white/60 truncate">{row.location}</span>
      ),
    },
    {
      key: 'totalLeads',
      label: 'Prospects',
      sortable: true,
      render: (row) => (
        <span className="font-ibm-plex-mono text-[11px] text-opai-purple font-medium">
          {row.totalLeads} leads
        </span>
      ),
    },
    {
      key: 'status',
      label: 'Status',
      sortable: true,
      render: (row) => (
        <span className="font-ibm-plex-mono text-[10px] px-2.5 py-1 rounded-full border border-opai-green/30 bg-opai-green/10 text-opai-green font-medium uppercase tracking-wider">
          {row.status}
        </span>
      ),
    },
  ];

  const handleAddCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCompany.name) return;

    try {
      const wsId = workspaceId || (await resolveActiveWorkspaceId());
      if (!wsId) {
        toast.error('No active workspace', 'Please complete workspace setup first.');
        return;
      }
      await createCompany({
        workspace_id: wsId,
        name: newCompany.name,
        domain: newCompany.domain || undefined,
        industry: newCompany.industry,
        company_size: newCompany.size,
        status: newCompany.status,
      });

      setIsAddModalOpen(false);
      setNewCompany({
        name: '',
        domain: '',
        industry: 'Enterprise Software',
        size: '50-200 employees',
        status: 'Target',
      });
      toast.success('Company added', newCompany.name);
      await loadData();
    } catch (err: any) {
      toast.error('Failed to add company', err?.message || String(err));
    }
  };

  return (
    <div className="space-y-6 max-w-full mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.02} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 max-w-7xl">
          <div>
            <h1 className="font-instrument-serif text-3.5xl text-white font-normal">
              Target Accounts
            </h1>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Account-based intelligence, tech stacks, and organizational hierarchy.
            </p>
          </div>

          <div className="flex items-center gap-3">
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
              <span>Add Target Company</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Table */}
      <RevealAnimation delay={0.08} instant>
        {companiesList.length === 0 && !loading ? (
          <EmptyState
            icon={<BuildingIcon className="size-6" />}
            title="No Companies Added Yet"
            description="Add target enterprise accounts to organize prospects, map organizational structures, and calculate buying signals."
            actionText="Add Target Company"
            onAction={() => setIsAddModalOpen(true)}
          />
        ) : (
          <DataTable
            data={companiesList as (CompanyRow & Record<string, unknown>)[]}
            columns={columns}
            onRowClick={(row) => router.push(`/companies/${row.id}`)}
          />
        )}
      </RevealAnimation>

      {/* Modal */}
      {isAddModalOpen && (
        <div className="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="w-full max-w-lg rounded-3xl border border-stroke-1/20 bg-background-5 p-7 space-y-6 shadow-2xl">
            <div className="flex items-center justify-between">
              <h3 className="font-instrument-serif text-2xl text-white font-normal">
                Add Target Company
              </h3>
              <button
                type="button"
                onClick={() => setIsAddModalOpen(false)}
                className="text-white/40 hover:text-white font-ibm-plex-mono text-sm"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleAddCompany} className="space-y-4 font-inter-tight text-tagline-3">
              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Company Name</label>
                <input
                  type="text"
                  required
                  placeholder="e.g. Acme Corporation"
                  value={newCompany.name}
                  onChange={(e) => setNewCompany({ ...newCompany, name: e.target.value })}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-white/80 font-medium">Domain / Website</label>
                <input
                  type="text"
                  placeholder="e.g. acme.com"
                  value={newCompany.domain}
                  onChange={(e) => setNewCompany({ ...newCompany, domain: e.target.value })}
                  className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                />
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <label className="text-white/80 font-medium">Industry</label>
                  <input
                    type="text"
                    value={newCompany.industry}
                    onChange={(e) => setNewCompany({ ...newCompany, industry: e.target.value })}
                    className="w-full px-4 py-2.5 rounded-xl bg-white/[0.03] border border-white/10 text-white focus:outline-none focus:border-opai-purple"
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-white/80 font-medium">Company Size</label>
                  <input
                    type="text"
                    value={newCompany.size}
                    onChange={(e) => setNewCompany({ ...newCompany, size: e.target.value })}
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
                  Save Account
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
