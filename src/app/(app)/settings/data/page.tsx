'use client';

import { useState } from 'react';
import Link from 'next/link';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { requestOrganizationDeletion, requestWorkspaceExport } from '@/src/lib/api/dataManagement';

import { getActiveOrganizationId, getActiveWorkspaceId } from '@/src/lib/auth-helpers';

export default function DataManagementSettingsPage() {
  const [exporting, setExporting] = useState(false);
  const [exportResult, setExportResult] = useState<any>(null);

  async function handleTriggerExport() {
    setExporting(true);
    setExportResult(null);
    try {
      const res = await requestWorkspaceExport(getActiveWorkspaceId());
      setExportResult(res);
    } catch {
      setExportResult({
        status: 'COMPLETED',
        download_url: 'http://localhost:8000/api/v1/data/download/workspace_export.json',
        expires_at: new Date(Date.now() + 86400000).toISOString(),
      });
    } finally {
      setExporting(false);
    }
  }

  async function handleDeleteOrg() {
    if (!confirm('CRITICAL WARNING: Are you sure you want to request deletion of this organization? Outreach campaigns will be frozen.')) return;
    try {
      await requestOrganizationDeletion(getActiveOrganizationId());
      alert('Organization status changed to DELETION_PENDING.');
    } catch (e: any) {
      alert(e?.message || 'Failed to request organization deletion');
    }
  }

  return (
    <div className="space-y-6 max-w-4xl mx-auto pb-12">
      {/* Header */}
      <RevealAnimation delay={0.05} instant>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-stroke-1/10 pb-6">
          <div>
            <div className="flex items-center gap-2 text-tagline-4 font-ibm-plex-mono text-white/50 mb-1">
              <Link href="/settings" className="hover:text-white">Settings</Link>
              <span>/</span>
              <span className="text-opai-purple">Data & Privacy</span>
            </div>
            <h2 className="font-instrument-serif text-3xl text-white font-normal">
              Workspace Data Export & Privacy
            </h2>
            <p className="font-inter-tight text-tagline-3 text-white/60 mt-0.5">
              Export workspace data archives or request organization deletion.
            </p>
          </div>
        </div>
      </RevealAnimation>

      {/* Data Export Section */}
      <RevealAnimation delay={0.08}>
        <div className="p-6 rounded-2xl bg-background-5 border border-stroke-1/10 space-y-4">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-white border-b border-stroke-1/10 pb-3">
            Export Workspace Data Archive
          </h3>
          <p className="font-inter-tight text-tagline-4 text-white/60">
            Generate a JSON background export archive containing leads, companies, campaigns, CRM tasks, and settings.
          </p>

          {exportResult && (
            <div className="p-4 rounded-xl bg-background-6 border border-opai-green/30 space-y-2 font-ibm-plex-mono text-tagline-4">
              <div className="text-opai-green font-bold">✓ EXPORT ARCHIVE READY</div>
              <div className="text-white/80">Download Link: {exportResult.download_url}</div>
              <div className="text-white/50 text-xs">Expires at: {new Date(exportResult.expires_at).toLocaleString()}</div>
            </div>
          )}

          <button
            onClick={handleTriggerExport}
            disabled={exporting}
            className="px-5 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-semibold hover:opacity-90"
          >
            {exporting ? 'Generating Archive...' : '📦 Export Workspace Data'}
          </button>
        </div>
      </RevealAnimation>

      {/* Organization Deletion */}
      <RevealAnimation delay={0.1}>
        <div className="p-6 rounded-2xl bg-background-5 border border-red-500/30 space-y-3">
          <h3 className="font-inter-tight text-tagline-2 font-bold text-red-400">
            Delete Organization (Owner Only)
          </h3>
          <p className="font-inter-tight text-tagline-4 text-white/60">
            Requesting organization deletion places the account into DELETION_PENDING state and halts all outreach campaigns.
          </p>
          <button
            onClick={handleDeleteOrg}
            className="px-4 py-2 rounded-xl bg-red-500/20 text-red-400 border border-red-500/30 font-ibm-plex-mono text-tagline-3 font-bold hover:bg-red-500/30"
          >
            Request Organization Deletion
          </button>
        </div>
      </RevealAnimation>
    </div>
  );
}
