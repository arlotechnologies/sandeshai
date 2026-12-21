'use client';

import { use, useEffect, useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import EmptyState from '@/src/components/app/empty-state/empty-state';
import { CardSkeleton } from '@/src/components/app/loading-skeleton/loading-skeleton';
import { getCompany, Company, analyzeCompany, CompanyIntelligence, getCompanyIntelligence } from '@/src/lib/api/companies';
import { getLeads, Lead } from '@/src/lib/api/leads';
import { SparklesIcon, BuildingIcon, UsersIcon } from '@/src/components/shared/icons/untitled-icons';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';
import { useToast } from '@/src/context/ToastContext';

export default function CompanyDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  const companyId = resolvedParams.id;
  const toast = useToast();
  const [workspaceId, setWorkspaceId] = useState('');

  const [company, setCompany] = useState<Company | null>(null);
  const [companyLeads, setCompanyLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [cIntel, setCIntel] = useState<CompanyIntelligence | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  useEffect(() => {
    let isMounted = true;
    async function loadData() {
      try {
        setLoading(true);
        const wsId = await resolveActiveWorkspaceId();
        if (!isMounted || !wsId) {
          if (isMounted) setCompany(null);
          return;
        }
        setWorkspaceId(wsId);
        const compData = await getCompany(companyId, wsId);
        if (!isMounted) return;
        setCompany(compData);

        // Fetch company leads and intelligence in parallel
        Promise.all([
          getCompanyIntelligence(wsId, companyId).catch(() => null),
          getLeads(wsId).catch(() => ({ items: [] })),
        ]).then(([intelData, leadsRes]) => {
          if (!isMounted) return;
          setCIntel(intelData);
          const allLeads = Array.isArray(leadsRes) ? leadsRes : (leadsRes.items || []);
          const matched = allLeads.filter(
            (l: Lead) => l.company_id === companyId || l.company_name?.toLowerCase() === compData.name.toLowerCase()
          );
          setCompanyLeads(matched);
        });
      } catch (err) {
        console.error('Error loading company detail:', err);
        if (isMounted) setCompany(null);
      } finally {
        if (isMounted) setLoading(false);
      }
    }

    loadData();
    return () => {
      isMounted = false;
    };
  }, [companyId]);

  async function handleAnalyzeCompany() {
    if (!workspaceId) return;
    setAnalyzing(true);
    try {
      const data = await analyzeCompany(workspaceId, companyId);
      setCIntel(data);
      toast.success('Analysis complete', 'Company intelligence updated.');
    } catch (e: unknown) {
      toast.error('Company analysis failed', e instanceof Error ? e.message : 'Error occurred');
    } finally {
      setAnalyzing(false);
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

  if (!company) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto pb-12">
        <Link
          href="/companies"
          className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
        >
          ← Back to Companies
        </Link>
        <EmptyState
          icon="🏢"
          title="Company Not Found"
          description="The requested company record could not be found in your active workspace."
          action={{ label: 'Return to Target Accounts', href: '/companies' }}
        />
      </div>
    );
  }

  const domain = company.domain || company.website || 'No domain';
  const size = company.company_size || company.size || (company.employee_count ? `${company.employee_count} employees` : 'N/A');
  const industry = company.industry || 'Technology / SaaS';
  const location = company.location || company.country || 'Global';

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* Back Link */}
      <Link
        href="/companies"
        className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
      >
        ← Back to Companies
      </Link>

      {/* Header Company Card */}
      <RevealAnimation delay={0.05} instant>
        <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 md:p-8 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="flex items-center gap-5">
            <div className="size-16 rounded-2xl bg-background-4 border border-stroke-1/10 flex items-center justify-center text-3xl shrink-0 shadow-lg">
              🏢
            </div>
            <div className="space-y-1">
              <div className="flex items-center gap-3">
                <h2 className="font-instrument-serif text-3xl text-white font-normal">{company.name}</h2>
                <span className="font-ibm-plex-mono text-tagline-4 bg-opai-green/20 text-opai-green border border-opai-green/30 px-2.5 py-0.5 rounded-full font-semibold">
                  Status: {company.status || 'Target'}
                </span>
              </div>
              <p className="font-inter-tight text-tagline-2 text-white/70">
                {industry} • <span className="text-white font-medium">{size}</span>
              </p>
              <div className="flex flex-wrap items-center gap-4 font-ibm-plex-mono text-tagline-4 text-white/40 pt-1">
                <span>🌐 {domain}</span>
                <span>📍 {location}</span>
                <span>👥 {companyLeads.length} associated leads</span>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <button
              type="button"
              disabled={analyzing}
              onClick={handleAnalyzeCompany}
              className="px-5 py-2.5 rounded-xl bg-linear-to-r from-opai-purple to-opai-cyan text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90 transition-opacity cursor-pointer disabled:opacity-50 flex items-center gap-2"
            >
              <SparklesIcon className="size-4 text-white" />
              <span>{analyzing ? 'Analyzing Account...' : 'Analyze Company Intelligence'}</span>
            </button>
          </div>
        </div>
      </RevealAnimation>

      {/* Grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {/* Left 2 Cols */}
        <div className="md:col-span-2 space-y-6">
          {/* AI Intelligence Section */}
          {cIntel ? (
            <RevealAnimation delay={0.1} instant>
              <div className="rounded-2xl border border-opai-purple/30 bg-background-5 p-6 space-y-4">
                <div className="flex items-center justify-between border-b border-stroke-1/10 pb-3">
                  <h3 className="font-inter-tight text-tagline-1 font-semibold text-white flex items-center gap-2">
                    <SparklesIcon className="size-4 text-opai-cyan" />
                    <span>AI Account Intelligence</span>
                  </h3>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple bg-opai-purple/10 px-2 py-0.5 rounded">
                    Model: {cIntel.model || 'Groq Llama 3.3'}
                  </span>
                </div>

                {cIntel.summary && <p className="font-inter-tight text-tagline-3 text-white/80">{cIntel.summary}</p>}

                {/* Segregation: Known Signals vs Inferences */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
                  <div className="p-4 rounded-xl bg-background-6 border border-opai-green/20 space-y-2">
                    <span className="font-ibm-plex-mono text-tagline-4 text-opai-green block font-semibold">
                      🟢 Verified Known Signals
                    </span>
                    <ul className="space-y-1 font-inter-tight text-tagline-4 text-white/80">
                      {cIntel.known_signals && cIntel.known_signals.length > 0 ? (
                        cIntel.known_signals.map((s, idx) => <li key={idx}>• {s}</li>)
                      ) : (
                        <li>• Basic domain & account metadata verified</li>
                      )}
                    </ul>
                  </div>

                  <div className="p-4 rounded-xl bg-background-6 border border-opai-cyan/20 space-y-2">
                    <span className="font-ibm-plex-mono text-tagline-4 text-opai-cyan block font-semibold">
                      💡 AI Inferences (Hypotheses)
                    </span>
                    <ul className="space-y-1 font-inter-tight text-tagline-4 text-white/80">
                      {cIntel.inferences && cIntel.inferences.length > 0 ? (
                        cIntel.inferences.map((inf, idx) => <li key={idx}>• {inf}</li>)
                      ) : (
                        <li>• No AI inferences generated yet</li>
                      )}
                    </ul>
                  </div>
                </div>

                {/* Suggested Angles */}
                {cIntel.suggested_angles && cIntel.suggested_angles.length > 0 && (
                  <div className="p-4 rounded-xl bg-opai-purple/10 border border-opai-purple/20 space-y-1.5">
                    <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple block font-semibold">
                      Suggested Outreach Angles:
                    </span>
                    <ul className="space-y-1 font-inter-tight text-tagline-3 text-white/90">
                      {cIntel.suggested_angles.map((ang, idx) => (
                        <li key={idx}>🎯 {ang}</li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </RevealAnimation>
          ) : (
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-3 text-center">
              <span className="text-2xl">🧠</span>
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">AI Account Intelligence</h3>
              <p className="font-inter-tight text-tagline-3 text-white/50 max-w-md mx-auto">
                Generate deep prospect signals, tech stack inferences, and tailored outreach angles with Groq AI.
              </p>
              <button
                type="button"
                onClick={handleAnalyzeCompany}
                disabled={analyzing}
                className="px-4 py-2 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-medium cursor-pointer"
              >
                {analyzing ? 'Analyzing Account...' : 'Run Account Analysis'}
              </button>
            </div>
          )}

          {/* Associated Decision Maker Leads */}
          <RevealAnimation delay={0.15} instant>
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                  Associated Decision Makers ({companyLeads.length})
                </h3>
                <Link href="/leads" className="font-ibm-plex-mono text-tagline-3 text-opai-purple hover:underline">
                  View All Leads →
                </Link>
              </div>

              {companyLeads.length > 0 ? (
                <div className="space-y-3">
                  {companyLeads.map((l) => {
                    const lName = l.full_name || `${l.first_name || ''} ${l.last_name || ''}`.trim() || l.email || 'Lead';
                    return (
                      <Link
                        key={l.id}
                        href={`/leads/${l.id}`}
                        className="flex items-center justify-between p-3.5 rounded-xl bg-background-6 border border-stroke-1/5 hover:border-opai-purple/30 transition-all"
                      >
                        <div className="flex items-center gap-3">
                          <div className="size-8 rounded-full bg-linear-to-tr from-opai-purple/40 to-opai-cyan/40 flex items-center justify-center font-bold text-xs text-white shrink-0">
                            {lName[0].toUpperCase()}
                          </div>
                          <div>
                            <span className="font-inter-tight font-medium text-white block">{lName}</span>
                            <span className="font-ibm-plex-mono text-tagline-4 text-white/40">{l.job_title || 'Prospect'}</span>
                          </div>
                        </div>
                        <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple bg-opai-purple/10 px-2.5 py-1 rounded-lg">
                          Status: {l.status}
                        </span>
                      </Link>
                    );
                  })}
                </div>
              ) : (
                <div className="p-6 text-center text-white/40 font-inter-tight text-tagline-3">
                  No decision makers linked to this account yet.
                </div>
              )}
            </div>
          </RevealAnimation>
        </div>

        {/* Right Col */}
        <div className="space-y-6">
          <RevealAnimation delay={0.2} instant>
            <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-4">
              <h3 className="font-inter-tight text-tagline-2 font-semibold text-white">Account Overview</h3>
              <div className="space-y-3 font-ibm-plex-mono text-tagline-3">
                <div className="flex justify-between py-1 border-b border-stroke-1/5">
                  <span className="text-white/40">Industry</span>
                  <span className="text-white">{industry}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-stroke-1/5">
                  <span className="text-white/40">Headcount</span>
                  <span className="text-white">{size}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-stroke-1/5">
                  <span className="text-white/40">Location</span>
                  <span className="text-white">{location}</span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-white/40">Created</span>
                  <span className="text-white">{new Date(company.created_at).toLocaleDateString()}</span>
                </div>
              </div>
            </div>
          </RevealAnimation>
        </div>
      </div>
    </div>
  );
}
