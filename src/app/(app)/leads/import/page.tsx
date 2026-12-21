'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { useToast } from '@/src/context/ToastContext';
import {
  CSVImportPreviewResponse,
  CSVImportResult,
  executeCSVImport,
  getImportHistory,
  ImportHistory,
  previewCSVImport,
} from '@/src/lib/api/leads';
import { resolveActiveWorkspaceId } from '@/src/lib/auth-helpers';

const APP_FIELDS = [
  { value: 'ignore', label: 'Ignore Column' },
  { value: 'email', label: 'Email Address' },
  { value: 'first_name', label: 'First Name' },
  { value: 'last_name', label: 'Last Name' },
  { value: 'full_name', label: 'Full Name' },
  { value: 'job_title', label: 'Job Title' },
  { value: 'company_name', label: 'Company Name' },
  { value: 'phone', label: 'Phone' },
  { value: 'location', label: 'Location' },
  { value: 'linkedin_url', label: 'LinkedIn URL' },
];

function guessAppField(header: string): string {
  const h = header.toLowerCase().trim();
  if (h.includes('email')) return 'email';
  if (h.includes('first')) return 'first_name';
  if (h.includes('last') || h.includes('surname')) return 'last_name';
  if (h === 'name' || h.includes('full name') || h.includes('full_name')) return 'full_name';
  if (h.includes('title') || h.includes('role') || h.includes('position')) return 'job_title';
  if (h.includes('company') || h.includes('org')) return 'company_name';
  if (h.includes('phone') || h.includes('mobile')) return 'phone';
  if (h.includes('location') || h.includes('city') || h.includes('country')) return 'location';
  if (h.includes('linkedin')) return 'linkedin_url';
  return 'ignore';
}

export default function ImportLeadsPage() {
  const router = useRouter();
  const toast = useToast();

  const [workspaceId, setWorkspaceId] = useState('');
  const [step, setStep] = useState(1);
  const [file, setFile] = useState<File | null>(null);
  const [csvContent, setCsvContent] = useState('');
  const [preview, setPreview] = useState<CSVImportPreviewResponse | null>(null);
  const [mappings, setMappings] = useState<Record<string, string>>({});
  const [duplicateStrategy, setDuplicateStrategy] = useState<'skip' | 'update' | 'create'>('skip');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<CSVImportResult | null>(null);
  const [history, setHistory] = useState<ImportHistory[]>([]);

  useEffect(() => {
    resolveActiveWorkspaceId().then((wsId) => {
      setWorkspaceId(wsId);
      if (wsId) {
        getImportHistory(wsId).then(setHistory).catch(() => {});
      }
    });
  }, []);

  const readFile = async (selected: File) => {
    setFile(selected);
    const text = await selected.text();
    setCsvContent(text);
  };

  const handleFileDrop = async (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files?.[0]) {
      await readFile(e.dataTransfer.files[0]);
    }
  };

  const handlePreview = async () => {
    if (!csvContent.trim()) {
      toast.error('No CSV data', 'Upload a valid CSV file with a header row.');
      return;
    }
    try {
      setBusy(true);
      const data = await previewCSVImport({
        filename: file?.name || 'import.csv',
        csv_content: csvContent,
      });
      setPreview(data);
      const autoMap: Record<string, string> = {};
      data.headers.forEach((h) => {
        autoMap[h] = guessAppField(h);
      });
      setMappings(autoMap);
      setStep(2);
    } catch (err: unknown) {
      toast.error('Preview failed', err instanceof Error ? err.message : 'Could not parse CSV.');
    } finally {
      setBusy(false);
    }
  };

  const handleImport = async () => {
    if (!workspaceId || !preview) {
      toast.error('Workspace unavailable', 'Please reload and try again.');
      return;
    }
    try {
      setBusy(true);
      const mappingList = preview.headers.map((csv_header) => ({
        csv_header,
        app_field: mappings[csv_header] || 'ignore',
      }));
      const res = await executeCSVImport({
        workspace_id: workspaceId,
        filename: file?.name || 'import.csv',
        csv_content: csvContent,
        mappings: mappingList,
        duplicate_strategy: duplicateStrategy,
      });
      setResult(res);
      toast.success('Import completed', `Created ${res.created_count} lead(s).`);
      getImportHistory(workspaceId).then(setHistory).catch(() => {});
    } catch (err: unknown) {
      toast.error('Import failed', err instanceof Error ? err.message : 'Could not execute import.');
    } finally {
      setBusy(false);
    }
  };

  const handleNext = () => {
    if (step === 1) handlePreview();
    else if (step === 2) setStep(3);
    else if (step === 3 && !result) handleImport();
    else router.push('/leads');
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6 pb-12">
      <Link
        href="/leads"
        className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
      >
        ← Back to Leads
      </Link>

      <RevealAnimation delay={0.05} instant>
        <div className="rounded-2xl border border-stroke-1/15 bg-background-5 p-6 md:p-10 space-y-8">
          <div>
            <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">
              STEP {step} OF 3
            </span>
            <h2 className="font-instrument-serif text-3xl text-white font-normal mt-1">
              Import Prospect Data
            </h2>
            <p className="font-inter-tight text-tagline-2 text-white/60">
              Upload a CSV file, map columns to Sandesh AI fields, and deduplicate automatically.
            </p>
          </div>

          <div className="h-1.5 w-full bg-background-3 rounded-full overflow-hidden">
            <div
              className="h-full bg-linear-to-r from-opai-purple to-opai-cyan transition-all duration-300"
              style={{ width: `${(step / 3) * 100}%` }}
            />
          </div>

          {step === 1 && (
            <div className="space-y-6">
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={handleFileDrop}
                className="border-2 border-dashed border-stroke-1/20 hover:border-opai-purple/50 rounded-2xl p-10 text-center transition-colors bg-background-6 flex flex-col items-center justify-center space-y-4"
              >
                <span className="text-4xl font-ibm-plex-mono text-opai-cyan">CSV</span>
                <div>
                  <h3 className="font-inter-tight text-tagline-1 font-medium text-white">
                    {file ? file.name : 'Drag and drop your CSV file here'}
                  </h3>
                  <p className="font-inter-tight text-tagline-3 text-white/50 mt-1">
                    UTF-8 .csv files with a header row (e.g. first_name, last_name, email, company_name)
                  </p>
                </div>
                <label className="px-5 py-2.5 rounded-xl bg-background-4 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3 cursor-pointer hover:bg-background-3 transition-colors">
                  Browse CSV File
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && readFile(e.target.files[0])}
                  />
                </label>
              </div>
            </div>
          )}

          {step === 2 && preview && (
            <div className="space-y-5">
              <div className="flex items-center justify-between">
                <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                  Column Mapping ({preview.total_rows} row{preview.total_rows === 1 ? '' : 's'} detected)
                </h3>
              </div>

              <div className="space-y-3">
                {preview.headers.map((header) => (
                  <div
                    key={header}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-xl bg-background-6 border border-stroke-1/10"
                  >
                    <div>
                      <span className="font-inter-tight text-tagline-2 text-white font-medium">{header}</span>
                      {preview.sample_rows[0]?.[header] && (
                        <span className="block font-ibm-plex-mono text-[11px] text-white/40 truncate max-w-xs">
                          Sample: {preview.sample_rows[0][header]}
                        </span>
                      )}
                    </div>
                    <select
                      value={mappings[header] || 'ignore'}
                      onChange={(e) => setMappings((prev) => ({ ...prev, [header]: e.target.value }))}
                      className="px-3 py-2 rounded-lg bg-background-5 border border-stroke-1/20 text-white font-ibm-plex-mono text-tagline-3"
                    >
                      {APP_FIELDS.map((f) => (
                        <option key={f.value} value={f.value}>
                          {f.label}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
            </div>
          )}

          {step === 3 && preview && (
            <div className="space-y-6">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                {result ? 'Import Summary' : 'Review & Execute Import'}
              </h3>

              {!result ? (
                <div className="space-y-4">
                  <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
                    <div className="flex justify-between text-tagline-3 font-ibm-plex-mono">
                      <span className="text-white/50">File Name</span>
                      <span className="text-white">{preview.filename}</span>
                    </div>
                    <div className="flex justify-between text-tagline-3 font-ibm-plex-mono">
                      <span className="text-white/50">Detected Rows</span>
                      <span className="text-white font-semibold">{preview.total_rows}</span>
                    </div>
                    <div className="flex justify-between text-tagline-3 font-ibm-plex-mono">
                      <span className="text-white/50">Mapped Fields</span>
                      <span className="text-opai-green">
                        {Object.values(mappings).filter((v) => v !== 'ignore').length}
                      </span>
                    </div>
                  </div>

                  <div>
                    <label className="block font-ibm-plex-mono text-tagline-4 text-white/60 mb-2">
                      Duplicate Strategy
                    </label>
                    <select
                      value={duplicateStrategy}
                      onChange={(e) => setDuplicateStrategy(e.target.value as 'skip' | 'update' | 'create')}
                      className="w-full px-3 py-2.5 rounded-xl bg-background-6 border border-stroke-1/20 text-white font-ibm-plex-mono text-tagline-3"
                    >
                      <option value="skip">Skip duplicates (recommended)</option>
                      <option value="update">Update existing records</option>
                      <option value="create">Create anyway</option>
                    </select>
                  </div>
                </div>
              ) : (
                <div className="p-5 rounded-xl bg-opai-green/10 border border-opai-green/30 space-y-2 font-ibm-plex-mono text-tagline-3">
                  <div className="text-opai-green font-bold">Import Complete</div>
                  <div className="text-white/80">Created: {result.created_count}</div>
                  <div className="text-white/80">Updated: {result.updated_count}</div>
                  <div className="text-white/80">Skipped: {result.skipped_count}</div>
                  {result.error_count > 0 && (
                    <div className="text-amber-300">Errors: {result.error_count}</div>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-between pt-4 border-t border-stroke-1/10">
            {step > 1 && !result ? (
              <button
                type="button"
                onClick={() => setStep((s) => s - 1)}
                className="px-5 py-2.5 rounded-xl border border-stroke-1/15 text-white/70 hover:text-white font-ibm-plex-mono text-tagline-3 cursor-pointer"
              >
                Back
              </button>
            ) : <div />}

            <button
              type="button"
              onClick={handleNext}
              disabled={busy || (step === 1 && !csvContent.trim())}
              className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-medium hover:bg-opai-purple/90 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              {busy
                ? 'Processing...'
                : step === 3
                ? result
                  ? 'View Leads →'
                  : `Import ${preview?.total_rows ?? 0} Rows`
                : 'Continue →'}
            </button>
          </div>
        </div>
      </RevealAnimation>

      {history.length > 0 && (
        <div className="rounded-2xl border border-stroke-1/10 bg-background-5 p-6 space-y-3">
          <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">Recent Imports</h3>
          <div className="space-y-2">
            {history.slice(0, 5).map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between p-3 rounded-xl bg-background-6 border border-stroke-1/10 font-ibm-plex-mono text-tagline-4"
              >
                <span className="text-white">{item.filename}</span>
                <span className="text-white/50">
                  {item.created_count} created • {item.skipped_count} skipped • {item.status}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
