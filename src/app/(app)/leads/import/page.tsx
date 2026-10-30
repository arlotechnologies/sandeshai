'use client';

import RevealAnimation from '@/src/components/animation/reveal-animation';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

export default function ImportLeadsPage() {
  const router = useRouter();
  const [step, setStep] = useState(1);
  const [file, setFile] = useState<File | null>(null);
  const [importing, setImporting] = useState(false);

  const handleFileDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    if (e.dataTransfer.files?.[0]) {
      setFile(e.dataTransfer.files[0]);
    }
  };

  const handleNext = () => {
    if (step === 1 && file) {
      setStep(2);
    } else if (step === 2) {
      setStep(3);
    } else if (step === 3) {
      setImporting(true);
      setTimeout(() => {
        router.push('/leads');
      }, 1000);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-6">
      {/* Back link */}
      <Link
        href="/leads"
        className="inline-flex items-center gap-2 font-ibm-plex-mono text-tagline-3 text-white/50 hover:text-white transition-colors"
      >
        ? Back to Leads
      </Link>

      {/* Main Container */}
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
              Upload a CSV file of prospects to enrich with AI scoring and enroll in outreach campaigns.
            </p>
          </div>

          {/* Progress Bar */}
          <div className="h-1.5 w-full bg-background-3 rounded-full overflow-hidden">
            <div
              className="h-full bg-linear-to-r from-opai-purple to-opai-cyan transition-all duration-300"
              style={{ width: `${(step / 3) * 100}%` }}
            />
          </div>

          {/* Step 1: Upload */}
          {step === 1 && (
            <div className="space-y-6">
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={handleFileDrop}
                className="border-2 border-dashed border-stroke-1/20 hover:border-opai-purple/50 rounded-2xl p-10 text-center transition-colors bg-background-6 flex flex-col items-center justify-center space-y-4"
              >
                <span className="text-5xl">??</span>
                <div>
                  <h3 className="font-inter-tight text-tagline-1 font-medium text-white">
                    {file ? file.name : 'Drag and drop your CSV file here'}
                  </h3>
                  <p className="font-inter-tight text-tagline-3 text-white/50 mt-1">
                    Supports .csv, .xlsx up to 50MB
                  </p>
                </div>
                <label className="px-5 py-2.5 rounded-xl bg-background-4 border border-stroke-1/15 text-white font-ibm-plex-mono text-tagline-3 cursor-pointer hover:bg-background-3 transition-colors">
                  Browse Files
                  <input
                    type="file"
                    accept=".csv,.xlsx"
                    className="hidden"
                    onChange={(e) => e.target.files?.[0] && setFile(e.target.files[0])}
                  />
                </label>
              </div>
            </div>
          )}

          {/* Step 2: Column Mapping */}
          {step === 2 && (
            <div className="space-y-4">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                Column Mapping
              </h3>
              <p className="font-inter-tight text-tagline-3 text-white/60">
                Match your CSV columns to Sandesh AI Lead properties.
              </p>

              <div className="space-y-3">
                {[
                  { field: 'Full Name', match: 'name_column' },
                  { field: 'Email Address', match: 'email_column' },
                  { field: 'Job Title', match: 'title_column' },
                  { field: 'Company Name', match: 'company_column' },
                ].map((row) => (
                  <div
                    key={row.field}
                    className="flex items-center justify-between p-4 rounded-xl bg-background-6 border border-stroke-1/10"
                  >
                    <span className="font-inter-tight text-tagline-2 text-white">{row.field}</span>
                    <span className="font-ibm-plex-mono text-tagline-3 text-opai-purple bg-opai-purple/10 px-3 py-1 rounded-lg">
                      Mapped to {row.match}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Step 3: Review & Options */}
          {step === 3 && (
            <div className="space-y-6">
              <h3 className="font-inter-tight text-tagline-1 font-semibold text-white">
                Review & Launch AI Scoring
              </h3>
              <div className="p-4 rounded-xl bg-background-6 border border-stroke-1/10 space-y-2">
                <div className="flex justify-between text-tagline-3 font-ibm-plex-mono">
                  <span className="text-white/50">File Name</span>
                  <span className="text-white">{file?.name || 'prospects.csv'}</span>
                </div>
                <div className="flex justify-between text-tagline-3 font-ibm-plex-mono">
                  <span className="text-white/50">Estimated Prospects</span>
                  <span className="text-white font-semibold">500 Leads</span>
                </div>
                <div className="flex justify-between text-tagline-3 font-ibm-plex-mono">
                  <span className="text-white/50">Auto AI Scoring</span>
                  <span className="text-opai-green">Enabled (Groq AI)</span>
                </div>
              </div>
            </div>
          )}

          {/* Action Footer */}
          <div className="flex items-center justify-between pt-4 border-t border-stroke-1/10">
            {step > 1 ? (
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
              disabled={step === 1 && !file}
              className="px-6 py-2.5 rounded-xl bg-opai-purple text-white font-ibm-plex-mono text-tagline-3 font-medium hover:bg-opai-purple/90 disabled:opacity-40 disabled:cursor-not-allowed transition-colors cursor-pointer"
            >
              {step === 3
                ? importing
                  ? 'Importing Leads...'
                  : 'Confirm & Import 500 Leads'
                : 'Continue ?'}
            </button>
          </div>
        </div>
      </RevealAnimation>
    </div>
  );
}
