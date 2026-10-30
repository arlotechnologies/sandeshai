import Hero from '@/src/components/services/hero';
import Partnerships from '@/src/components/services/partnerships';
import CTA from '@/src/components/shared/cta';
import { getServices } from '@/src/utils/getServices';
import { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Services - AI Marketing Agency || Sandesh AI',
};

const page = () => {
  const services = getServices();
  return (
  <main className="bg-background-5">
    <Hero services={services} />
    <Partnerships />
    <CTA className="bg-background-5! pt-20! md:pt-30! lg:pt-44!" />
  </main>
  );
};

export default page;
