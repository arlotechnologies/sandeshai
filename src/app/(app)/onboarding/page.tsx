'use client';

import RevealAnimation from '@/src/components/animation/reveal-animation';
import { SubmitPrimary } from '@/src/components/shared/ui/button/submit-primary';
import { useToast } from '@/src/context/ToastContext';
import { submitOnboarding } from '@/src/lib/api/onboarding';
import { getLocalSession, markOnboardingCompleted, setLocalSession } from '@/src/lib/auth-helpers';
import { useRouter } from 'next/navigation';
import { useState } from 'react';

const OBJECTIVES = [
  'Generate leads',
  'Book meetings',
  'Sell services',
  'Partnerships',
  'Recruiting',
  'Other',
];

export default function OnboardingPage() {
  const router = useRouter();
  const toast = useToast();
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);

  const [formData, setFormData] = useState({
    fullName: '',
    role: '',
    companyName: '',
    website: '',
    industry: '',
    productDescription: '',
    targetIndustry: '',
    targetLocation: '',
    companySize: '',
    decisionMakerRoles: '',
    outreachObjective: 'Book meetings',
    workspaceName: 'Sales Outreach',
  });

  const handleChange = (field: string, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleNextStep = async () => {
    if (step === 1 && (!formData.fullName.trim() || !formData.role.trim())) {
      toast.error('Required fields', 'Enter your name and role to continue.');
      return;
    }
    if (step === 2 && !formData.companyName.trim()) {
      toast.error('Required field', 'Enter your company name to continue.');
      return;
    }
    if (step < 6) {
      setStep((prev) => prev + 1);
      return;
    }

    try {
      setLoading(true);
      const res = await submitOnboarding({
        full_name: formData.fullName.trim(),
        role: formData.role.trim(),
        company_name: formData.companyName.trim(),
        website: formData.website.trim() || undefined,
        industry: formData.industry.trim() || undefined,
        company_size: formData.companySize.trim() || undefined,
        offering_name: formData.companyName.trim(),
        offering_description: formData.productDescription.trim() || undefined,
        target_industries: formData.targetIndustry.trim() || undefined,
        target_locations: formData.targetLocation.trim() || undefined,
        target_roles: formData.decisionMakerRoles.trim() || undefined,
        primary_goal: formData.outreachObjective,
        workspace_name: formData.workspaceName.trim() || 'Sales Outreach',
      });

      const current = getLocalSession();
      setLocalSession({
        id: current?.id || 'onboarded-user',
        email: current?.email || '',
        name: formData.fullName.trim(),
        organizationId: res.organization.id,
        workspaceId: res.workspace.id,
      });
      if (typeof window !== 'undefined') {
        localStorage.setItem('nexsas_workspace_id', res.workspace.id);
      }
      markOnboardingCompleted();
      toast.success('Workspace created', `${res.workspace.name} is ready.`);
      router.push('/dashboard');
    } catch (err: unknown) {
      toast.error('Setup failed', err instanceof Error ? err.message : 'Could not save onboarding profile.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-background-5 text-white/90 flex flex-col justify-between p-4 md:p-8">
      <div className="max-w-4xl mx-auto w-full flex items-center justify-between py-4 border-b border-stroke-1/10">
        <div className="flex items-center gap-2">
          <span className="size-3 rounded-full bg-opai-purple" />
          <span className="font-instrument-serif text-xl text-white">Sandesh AI Workspace Setup</span>
        </div>
        <div className="font-ibm-plex-mono text-tagline-4 text-white/60">
          Step {step} of 6
        </div>
      </div>

      <div className="max-w-4xl mx-auto w-full my-6">
        <div className="h-1.5 w-full bg-background-3 rounded-full overflow-hidden">
          <div
            className="h-full bg-linear-to-r from-opai-purple to-opai-cyan transition-all duration-500 ease-out"
            style={{ width: `${(step / 6) * 100}%` }}
          />
        </div>
      </div>

      <main className="max-w-2xl mx-auto w-full flex-1 flex flex-col justify-center my-8">
        <div className="bg-background-6 border border-stroke-1/11 rounded-2xl p-6 sm:p-10 shadow-2xl backdrop-blur-xl">
          {step === 1 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 1</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">Tell us about yourself</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">We personalize your AI assistant based on your role.</p>
                </div>
                <div className="space-y-4">
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Your Name</label>
                    <input
                      type="text"
                      value={formData.fullName}
                      onChange={(e) => handleChange('fullName', e.target.value)}
                      placeholder="Your full name"
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Role / Title</label>
                    <input
                      type="text"
                      value={formData.role}
                      onChange={(e) => handleChange('role', e.target.value)}
                      placeholder="Head of Sales, Founder, BDR..."
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                </div>
              </div>
            </RevealAnimation>
          )}

          {step === 2 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 2</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">Company Details</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">Used to create your organization and outreach defaults.</p>
                </div>
                <div className="space-y-4">
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Company Name</label>
                    <input
                      type="text"
                      value={formData.companyName}
                      onChange={(e) => handleChange('companyName', e.target.value)}
                      placeholder="Acme Inc."
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Website</label>
                    <input
                      type="url"
                      value={formData.website}
                      onChange={(e) => handleChange('website', e.target.value)}
                      placeholder="https://company.com"
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Industry</label>
                    <input
                      type="text"
                      value={formData.industry}
                      onChange={(e) => handleChange('industry', e.target.value)}
                      placeholder="SaaS, Agency, Healthcare..."
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                </div>
              </div>
            </RevealAnimation>
          )}

          {step === 3 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 3</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">What do you sell?</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">Helps the AI Engine write targeted outreach emails.</p>
                </div>
                <div>
                  <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Product / Service Description</label>
                  <textarea
                    rows={5}
                    value={formData.productDescription}
                    onChange={(e) => handleChange('productDescription', e.target.value)}
                    placeholder="Describe your value proposition and key pain points solved..."
                    className="w-full bg-background-5 border border-stroke-1/15 rounded-xl p-4 text-white focus:outline-none focus:border-opai-purple/60"
                  />
                </div>
              </div>
            </RevealAnimation>
          )}

          {step === 4 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 4</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">Target Market Criteria</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">Define your prospect universe.</p>
                </div>
                <div className="space-y-4">
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Target Industry</label>
                    <input
                      type="text"
                      value={formData.targetIndustry}
                      onChange={(e) => handleChange('targetIndustry', e.target.value)}
                      placeholder="B2B SaaS, FinTech..."
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Locations</label>
                      <input
                        type="text"
                        value={formData.targetLocation}
                        onChange={(e) => handleChange('targetLocation', e.target.value)}
                        placeholder="North America, EU..."
                        className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                      />
                    </div>
                    <div>
                      <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Company Size</label>
                      <input
                        type="text"
                        value={formData.companySize}
                        onChange={(e) => handleChange('companySize', e.target.value)}
                        placeholder="50-500 employees"
                        className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Decision Maker Titles</label>
                    <input
                      type="text"
                      value={formData.decisionMakerRoles}
                      onChange={(e) => handleChange('decisionMakerRoles', e.target.value)}
                      placeholder="VP Sales, Head of Growth..."
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                </div>
              </div>
            </RevealAnimation>
          )}

          {step === 5 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 5</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">Primary Objective</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">What is the main goal of your outbound sequences?</p>
                </div>
                <div className="grid grid-cols-2 gap-3.5">
                  {OBJECTIVES.map((obj) => (
                    <button
                      key={obj}
                      type="button"
                      onClick={() => handleChange('outreachObjective', obj)}
                      className={`p-4 rounded-xl border text-left transition-all cursor-pointer ${
                        formData.outreachObjective === obj
                          ? 'border-opai-purple bg-opai-purple/15 text-white'
                          : 'border-stroke-1/15 bg-background-5 text-white/70 hover:border-stroke-1/40'
                      }`}
                    >
                      <div className="font-inter-tight font-medium text-tagline-2">{obj}</div>
                    </button>
                  ))}
                </div>
              </div>
            </RevealAnimation>
          )}

          {step === 6 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-lemon">STEP 6 — REVIEW & LAUNCH</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">Confirm Your Workspace</h2>
                </div>
                <div>
                  <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Workspace Name</label>
                  <input
                    type="text"
                    value={formData.workspaceName}
                    onChange={(e) => handleChange('workspaceName', e.target.value)}
                    className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                  />
                </div>
                <div className="bg-background-5 border border-opai-purple/30 rounded-xl p-5 space-y-2 text-tagline-3 font-ibm-plex-mono">
                  <div className="flex justify-between"><span className="text-white/50">Organization</span><span className="text-white">{formData.companyName}</span></div>
                  <div className="flex justify-between"><span className="text-white/50">Owner</span><span className="text-white">{formData.fullName} ({formData.role})</span></div>
                  <div className="flex justify-between"><span className="text-white/50">Goal</span><span className="text-opai-green">{formData.outreachObjective}</span></div>
                </div>
                <p className="text-tagline-3 text-white/50 text-center">
                  Fine-tune your ICP anytime under <span className="text-white">AI Studio → ICP Builder</span>.
                </p>
              </div>
            </RevealAnimation>
          )}

          <div className="flex items-center justify-between mt-8 pt-6 border-t border-stroke-1/10">
            {step > 1 ? (
              <button
                type="button"
                onClick={() => setStep((prev) => prev - 1)}
                className="px-5 py-2.5 rounded-xl border border-stroke-1/15 text-white/70 hover:text-white hover:border-stroke-1/40 font-ibm-plex-mono text-tagline-3 cursor-pointer"
              >
                Back
              </button>
            ) : <div />}

            <SubmitPrimary type="button" onClick={handleNextStep} disabled={loading}>
              {step === 6 ? (loading ? 'Creating Workspace...' : 'Confirm & Launch Workspace') : 'Continue →'}
            </SubmitPrimary>
          </div>
        </div>
      </main>

      <div className="max-w-4xl mx-auto w-full text-center text-tagline-4 text-white/40 py-2">
        Sandesh AI Engine connected via Groq Cloud API.
      </div>
    </div>
  );
}
