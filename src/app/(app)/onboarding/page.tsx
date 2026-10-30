'use client';

import RevealAnimation from '@/src/components/animation/reveal-animation';
import { SubmitPrimary } from '@/src/components/shared/ui/button/submit-primary';
import { markOnboardingCompleted } from '@/src/lib/auth-helpers';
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
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);

  // Form State
  const [formData, setFormData] = useState({
    // Step 1
    fullName: 'Alex Vance',
    role: 'Head of Growth',
    // Step 2
    companyName: 'Acme Growth Systems',
    website: 'https://acmegrowth.com',
    industry: 'B2B SaaS / Software',
    // Step 3
    productDescription: 'An AI-powered outbound sales platform that helps enterprise sales teams generate pipeline through personalized multichannels sequences.',
    // Step 4
    targetIndustry: 'Technology, Financial Services, Healthcare',
    targetLocation: 'North America, Western Europe',
    companySize: '50-500 employees',
    decisionMakerRoles: 'VP of Sales, Chief Commercial Officer, Head of Demand Gen',
    // Step 5
    outreachObjective: 'Book meetings',
    // Step 6  AI Generated ICP
    aiGeneratedICP: {
      title: 'High-Growth Tech Sales Leadership ICP',
      summary: 'Sales & Revenue Executives at Mid-Market SaaS companies (50-500 FTEs) in North America looking to scale outbound SDR capacity without increasing headcount.',
      prioritySignals: ['Recently hired VP Sales', 'Using Salesforce or HubSpot', 'Active hiring for BDRs'],
    },
  });

  const handleChange = (field: string, value: string) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const handleNextStep = () => {
    if (step < 6) {
      setStep((prev) => prev + 1);
    } else {
      // Final submission
      setLoading(true);
      markOnboardingCompleted();
      setTimeout(() => {
        router.push('/dashboard');
      }, 600);
    }
  };

  return (
    <div className="min-h-screen bg-background-5 text-white/90 flex flex-col justify-between p-4 md:p-8">
      {/* Header Bar */}
      <div className="max-w-4xl mx-auto w-full flex items-center justify-between py-4 border-b border-stroke-1/10">
        <div className="flex items-center gap-2">
          <span className="size-3 rounded-full bg-opai-purple" />
          <span className="font-instrument-serif text-xl text-white">Sandesh AI Workspace Setup</span>
        </div>
        <div className="font-ibm-plex-mono text-tagline-4 text-white/60">
          Step {step} of 6
        </div>
      </div>

      {/* Progress Indicator */}
      <div className="max-w-4xl mx-auto w-full my-6">
        <div className="h-1.5 w-full bg-background-3 rounded-full overflow-hidden">
          <div
            className="h-full bg-linear-to-r from-opai-purple to-opai-cyan transition-all duration-500 ease-out"
            style={{ width: `${(step / 6) * 100}%` }}
          />
        </div>
      </div>

      {/* Main Wizard Form Card */}
      <main className="max-w-2xl mx-auto w-full flex-1 flex flex-col justify-center my-8">
        <div className="bg-background-6 border border-stroke-1/11 rounded-2xl p-6 sm:p-10 shadow-2xl backdrop-blur-xl">
          {/* STEP 1: About you */}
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
                      placeholder="Alex Vance"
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

          {/* STEP 2: Company */}
          {step === 2 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 2</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">Company Details</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">Used to customize your outbound domain & outreach signature.</p>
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

          {/* STEP 3: What do you sell? */}
          {step === 3 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div>
                  <span className="font-ibm-plex-mono text-tagline-4 text-opai-purple">STEP 3</span>
                  <h2 className="text-is-heading-3 font-normal text-white mt-1">What do you sell?</h2>
                  <p className="text-tagline-2 text-white/60 mt-1">Describe your product/service so AI Engine can write targeted emails.</p>
                </div>

                <div>
                  <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Product / Service Description</label>
                  <textarea
                    rows={5}
                    value={formData.productDescription}
                    onChange={(e) => handleChange('productDescription', e.target.value)}
                    placeholder="Describe value prop, key pain points solved, and pricing tier..."
                    className="w-full bg-background-5 border border-stroke-1/15 rounded-xl p-4 text-white focus:outline-none focus:border-opai-purple/60"
                  />
                </div>
              </div>
            </RevealAnimation>
          )}

          {/* STEP 4: Who are you targeting? */}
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
                        className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                      />
                    </div>
                    <div>
                      <label className="text-tagline-3 block mb-1.5 text-white/80 font-medium">Company Size</label>
                      <input
                        type="text"
                        value={formData.companySize}
                        onChange={(e) => handleChange('companySize', e.target.value)}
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
                      className="w-full bg-background-5 border border-stroke-1/15 rounded-xl px-4 py-3 text-white focus:outline-none focus:border-opai-purple/60"
                    />
                  </div>
                </div>
              </div>
            </RevealAnimation>
          )}

          {/* STEP 5: Outreach objective */}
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

          {/* STEP 6: AI Generated ICP Review */}
          {step === 6 && (
            <RevealAnimation delay={0.1} instant>
              <div className="space-y-6">
                <div className="flex items-center justify-between">
                  <div>
                    <span className="font-ibm-plex-mono text-tagline-4 text-opai-lemon">STEP 6  AI AGENT OUTPUT</span>
                    <h2 className="text-is-heading-3 font-normal text-white mt-1">Generated Ideal Customer Profile</h2>
                  </div>
                  <span className="px-3 py-1 bg-opai-green/15 text-opai-green text-tagline-4 font-ibm-plex-mono rounded-full border border-opai-green/30">
                    Groq AI Ready
                  </span>
                </div>

                <div className="bg-background-5 border border-opai-purple/30 rounded-xl p-5 space-y-4">
                  <div className="font-inter-tight text-lg font-semibold text-white">
                    {formData.aiGeneratedICP.title}
                  </div>
                  <p className="text-tagline-2 text-white/70">
                    {formData.aiGeneratedICP.summary}
                  </p>

                  <div className="pt-2">
                    <span className="text-tagline-4 font-ibm-plex-mono text-white/50 block mb-2 uppercase">Priority Signals</span>
                    <div className="flex flex-wrap gap-2">
                      {formData.aiGeneratedICP.prioritySignals.map((signal) => (
                        <span key={signal} className="bg-background-3 px-3 py-1 rounded-lg text-tagline-3 text-white/80 border border-stroke-1/10">
                          ? {signal}
                        </span>
                      ))}
                    </div>
                  </div>
                </div>

                <p className="text-tagline-3 text-white/50 text-center">
                  You can edit this ICP anytime under <span className="text-white">AI Studio ? ICP Builder</span>.
                </p>
              </div>
            </RevealAnimation>
          )}

          {/* Action Buttons */}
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
              {step === 6 ? (loading ? 'Launching Dashboard...' : 'Confirm & Launch Workspace') : 'Continue ?'}
            </SubmitPrimary>
          </div>
        </div>
      </main>

      {/* Footer */}
      <div className="max-w-4xl mx-auto w-full text-center text-tagline-4 text-white/40 py-2">
        Sandesh AI AI Engine connected via Groq Cloud API.
      </div>
    </div>
  );
}
