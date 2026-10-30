import PartnerShips from '@/src/components/home/partner-ships';
import CTA from '@/src/components/shared/cta';
import { generateMetadata } from '@/src/utils/generateMetaData';
import { Metadata } from 'next';
import AboutAchievement from '@/src/components/about/about-achievement';
import AboutFaq from '@/src/components/about/about-faq';
import AboutHero from '@/src/components/about/about-hero';
import AboutProcess from '@/src/components/about/about-process';
import AboutWhyChooseUs from '@/src/components/about/about-why-choose-us';

export const metadata: Metadata = {
  ...generateMetadata(),
  title: 'About Us - AI Marketing Agency || Sandesh AI',
};

const AboutPage = () => (
  <main className="bg-background-7">
    <AboutHero />
    <AboutAchievement />
    <AboutProcess />
    <AboutWhyChooseUs />
    <PartnerShips className="lp:py-44! py-20! md:py-25! lg:py-30!" />
    <AboutFaq />
    <CTA className="pt-20! md:pt-30! lg:pt-44!" />
  </main>
);

export default AboutPage;
