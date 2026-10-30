import RevealAnimation from '@/src/components/animation/reveal-animation';
import AvatarItem from '@/src/components/shared/ui/avatar-reveal/avatar-item';
import AvatarReveal from '@/src/components/shared/ui/avatar-reveal/avatar-reveal';
import { PrimaryLinkButton } from '@/src/components/shared/ui/button/primary-link-button';
import { DefaultLinkButton } from '@/src/components/shared/ui/button/default-link-button';
import Image from 'next/image';
import AnimateGradient from './animate-gradient';
import GradientImg from './gradient-img';

const avatars = [
  '/images/opai-avatar-img-01.png',
  '/images/opai-avatar-img-02.png',
  '/images/opai-avatar-img-03.png',
  '/images/opai-avatar-img-04.png',
];

const platformFeatures = [
  { title: 'AI Lead Intelligence', src: '/images/icons/scapic-with-black-text.svg', href: '/dashboard' },
  { title: 'Smart Campaigns', src: '/images/icons/outreach-with-black-text.svg', href: '/campaigns' },
  { title: 'Unified Inbox', src: '/images/icons/hotjar-with-black-text.svg', href: '/inbox' },
  { title: 'Sandesh AI Copilot', src: '/images/icons/stripe-with-black-text.svg', href: '/copilot' },
];

const Hero = () => (
  <section className="bg-background-5 relative overflow-hidden pt-[150px] pb-16 md:pb-24 lg:pt-[200px] lg:pb-28 xl:pt-[220px] xl:pb-36 2xl:pb-44">
    <div className="main-container relative z-20">
      <div className="space-y-4 text-center md:space-y-5">
        <RevealAnimation delay={0.1}>
          <div className="inline-flex items-center gap-2 rounded-full border border-opai-purple/30 bg-opai-purple/10 px-4 py-1.5 backdrop-blur-md">
            <span className="size-2 rounded-full bg-opai-lemon animate-pulse" />
            <span className="font-ibm-plex-mono text-tagline-3 text-white/90">Sandesh AI — Autonomous B2B Outreach Platform</span>
          </div>
        </RevealAnimation>

        <RevealAnimation delay={0.15}>
          <h1 className="text-is-heading-3 md:text-is-heading-2 lg:text-is-heading-1 font-normal text-white/90 max-md:leading-[1.1]">
            Turn outreach into
            <br className="hidden sm:block" />
            <span className="font-instrument-serif text-opai-cyan italic"> opportunity.</span>
          </h1>
        </RevealAnimation>

        <RevealAnimation delay={0.2}>
          <p className="text-tagline-2 mx-auto max-w-2xl font-normal text-white/70">
            AI-powered sales outreach, lead intelligence, CRM, campaigns, automation, and AI Copilot in one modern platform.
          </p>
        </RevealAnimation>
      </div>

      <div className="space-y-8 pt-10 lg:pt-14">
        <RevealAnimation delay={0.3}>
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <PrimaryLinkButton href="/sign-up" displayClassName="w-full sm:w-auto px-7 py-3.5 text-sm font-semibold">
              Get Started
            </PrimaryLinkButton>
            <DefaultLinkButton href="/dashboard" className="w-full sm:w-auto px-7 py-3.5 text-sm font-semibold">
              View Demo
            </DefaultLinkButton>
          </div>
        </RevealAnimation>

        <div className="flex items-center justify-center gap-4 max-[375px]:flex-col">
          <AvatarReveal
            className="flex -space-x-2.5"
            direction="left"
            stagger={0.08}
            markers={false}
          >
            {avatars.map((src, i) => (
              <AvatarItem key={src} className="inline-block shrink-0">
                <Image
                  src={src}
                  alt={`Avatar ${i + 1}`}
                  width={36}
                  height={36}
                  className="inline-block size-9 rounded-full object-cover ring-2 ring-white/20"
                />
              </AvatarItem>
            ))}
            <AvatarItem>
              <div className="text-tagline-4 inline-flex size-9 items-center justify-center rounded-full bg-[#0d0d1280] font-medium text-white/80 ring-2 ring-white/20 backdrop-blur-[6px]">
                5k+
              </div>
            </AvatarItem>
          </AvatarReveal>
          <RevealAnimation delay={0.4}>
            <div className="text-left max-[375px]:text-center">
              <p className="text-tagline-3 block font-medium text-white/90">Trusted by 5,000+ Revenue Teams</p>
              <p className="text-tagline-4 text-white/60">Generating 2M+ qualified outreach touchpoints monthly</p>
            </div>
          </RevealAnimation>
        </div>
      </div>

      {/* Hero Feature Pills */}
      <div className="flex flex-wrap items-center justify-center gap-3 pt-12 md:pt-16">
        {platformFeatures.map((item, i) => (
          <RevealAnimation key={item.title} delay={0.1 + i * 0.1}>
            <div className="flex items-center gap-2.5 rounded-xl border border-stroke-1/15 bg-background-6/60 px-4 py-2.5 backdrop-blur-md transition-all hover:border-opai-purple/40 hover:bg-background-4/80">
              <span className="size-2 rounded-full bg-opai-purple" />
              <span className="font-inter-tight text-tagline-3 font-medium text-white/80">{item.title}</span>
            </div>
          </RevealAnimation>
        ))}
      </div>
    </div>

    <figure className="absolute bottom-0 left-1/2 z-0 size-full max-w-[1390px] -translate-x-1/2 md:-bottom-10 lg:bottom-0">
      <AnimateGradient />
    </figure>
    <GradientImg
      imagePath="/images/gradient/opai-2.png"
      className="absolute bottom-0 left-0 z-4 h-[696px] w-full min-[2000px]:bottom-0 md:-bottom-4 md:h-[540px] lg:h-[796px] 2xl:h-[796px]"
    />
  </section>
);

export default Hero;
