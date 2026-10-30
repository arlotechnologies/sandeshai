'use client';

import PricingImage from '@/public/images/opai-img-109.png';
import RevealAnimation from '@/src/components/animation/reveal-animation';
import { CheckIcon } from '@/src/components/shared/icon';
import { PrimaryLinkButton } from '@/src/components/shared/ui/button/primary-link-button';
import Image from 'next/image';

const selfHostedFeatures = [
  'Unlimited local development & usage',
  'Local AI intelligence powered by Ollama',
  'Complete campaign & sequence builder',
  'Full lead management & lead scoring',
  'AI personalization & research summarization',
  'Lightweight CRM & visual pipeline',
  'n8n workflow automations & webhooks',
  'Unified inbox & reply classification',
  'Self-hosted Umami / product analytics',
];

const PricingPlan = () => {
  return (
    <section className="price-scope pt-28 md:pt-39 pb-16">
      <div className="main-container">
        <div className="space-y-14 md:space-y-[70px]">
          <div className="space-y-3 text-center">
            <RevealAnimation delay={0.1} instant>
              <h2 className="font-instrument-serif text-is-heading-4 md:text-is-heading-3 lg:text-is-heading-2 font-normal text-white/90">
                100% Free & Self-Hosted
              </h2>
            </RevealAnimation>
            <RevealAnimation delay={0.2} instant>
              <p className="font-inter-tight text-tagline-2 font-normal text-white/60 max-w-xl mx-auto">
                Deploy locally or on your server. Powered by open-source technologies with zero mandatory API subscription costs.
              </p>
            </RevealAnimation>
          </div>

          <RevealAnimation delay={0.3} instant>
            <div className="bg-background-4 flex flex-col-reverse items-center justify-center gap-y-4 rounded-[20px] p-2 lg:flex-row">
              <figure className="size-full h-fit w-full overflow-hidden rounded-xl lg:h-[640px] lg:basis-1/2">
                <Image
                  src={PricingImage}
                  alt="Self-hosted software"
                  width={600}
                  height={640}
                  className="size-full object-cover"
                />
              </figure>

              <div className="bg-background-6 w-full rounded-xl p-8 lg:p-10 lg:basis-1/2">
                <div className="mb-4 inline-block rounded-full bg-opai-purple/20 px-3 py-1 font-ibm-plex-mono text-tagline-4 text-opai-purple">
                  COMMUNITY EDITION
                </div>

                <div className="mb-6 space-y-2">
                  <h3 className="font-instrument-serif text-is-heading-3 font-normal text-white/90">
                    Self-Hosted Platform
                  </h3>
                  <p className="font-inter-tight text-tagline-2 font-normal text-white/60">
                    Full control over your data, AI models, and email infrastructure.
                  </p>
                </div>

                <h4 className="border-stroke-1/11 font-instrument-serif text-is-heading-2 space-x-1 border-b pb-5 font-normal text-white/90">
                  <span className="text-is-heading-4 mr-1">$</span>0
                  <span className="font-inter-tight text-tagline-2 font-normal text-white/60">
                    / forever free
                  </span>
                </h4>

                <div className="space-y-8 pt-6">
                  <ul className="space-y-3.5">
                    {selfHostedFeatures.map((feature) => (
                      <li
                        key={feature}
                        className="font-inter-tight text-tagline-2 flex items-center justify-start gap-x-3 text-left font-normal text-white/90"
                      >
                        <span className="flex size-5 shrink-0 items-center justify-center rounded-full bg-opai-green/20 text-opai-green">
                          <CheckIcon className="size-3.5" />
                        </span>
                        {feature}
                      </li>
                    ))}
                  </ul>

                  <div className="pt-2">
                    <PrimaryLinkButton href="/sign-up" displayClassName="w-full justify-center py-3">
                      Get Started Now
                    </PrimaryLinkButton>
                    <p className="mt-3 text-tagline-4 text-center text-white/40">
                      * Optional third-party integrations (e.g. paid SMTP providers or proprietary AI APIs) may incur separate costs.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </RevealAnimation>
        </div>
      </div>
    </section>
  );
};

export default PricingPlan;
