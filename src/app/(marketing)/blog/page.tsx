import BlogHero from '@/src/components/blog/blog-hero';
import BlogList from '@/src/components/blog/blog-list';
import CTA from '@/src/components/shared/cta';
import { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Blog - AI Marketing Agency || Sandesh AI',
};

const page = () => {
  return (
    <main className="bg-background-5">
      <BlogHero />
      <BlogList />
      <CTA className="pt-20! md:pt-30! lg:pt-44!" />
    </main>
  );
};

export default page;
