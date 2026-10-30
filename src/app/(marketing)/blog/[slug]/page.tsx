import { DetailsHero } from '@/src/components/blog/details-hero';
import { DetailsMarkdown } from '@/src/components/blog/details-markdown';
import { DetailsRelatedArticles } from '@/src/components/blog/details-related-articles';
import CTA from '@/src/components/shared/cta';
import { generateMetadata as buildMetadata } from '@/src/utils/generateMetaData';
import { getBlogPosts } from '@/src/utils/getBlogPosts';
import getMarkDownContent from '@/src/utils/getMarkDownContent';
import getMarkDownData from '@/src/utils/getMarkDownData';
import type { Metadata } from 'next';
import { notFound } from 'next/navigation';

export async function generateStaticParams() {
  const posts = getMarkDownData('src/data/blog');
  return posts?.map((post) => ({ slug: post?.slug })) ?? [];
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  try {
    const blog = getMarkDownContent('src/data/blog', slug);
    const data = blog?.data ?? {};
    const title = (data?.title as string) ?? 'Blog';
    const description = (data?.description as string) ?? (data?.excerpt as string) ?? undefined;
    const imageUrl = (data?.image as string) ?? undefined;
    return buildMetadata(
      `${title} | Sandesh AI`,
      description,
      `/blog/${slug}`,
      imageUrl
    );
  } catch {
    return buildMetadata(
      'Blog | Sandesh AI',
      undefined,
      `/blog/${slug}`
    );
  }
}

const page = async ({ params }: { params: Promise<{ slug: string }> }) => {
  const { slug } = await params;

  let blog;
  try {
    blog = getMarkDownContent('src/data/blog', slug);
  } catch {
    notFound();
  }

  const data = blog?.data ?? {};
  const title = (data?.title as string) ?? '';
  const date = (data?.date as string) ?? '';
  const image = (data?.image as string) ?? '';
  const excerpt = (data?.excerpt as string) ?? '';
  const author = (data?.author as string) ?? undefined;
  const authorImage = (data?.authorImage as string) ?? undefined;
  const readingTime = (data?.readingTime as string) ?? undefined;

  const allPosts = getBlogPosts();

  const contentImages: [string, string?] | undefined = image ? [image, image] : undefined;

  return (
    <>
      <DetailsHero
        title={title}
        author={author}
        authorImage={authorImage}
        date={date}
        readingTime={readingTime}
        image={image}
        excerpt={excerpt}
      />
      <DetailsMarkdown
        content={blog?.content ?? ''}
        contentImages={contentImages}
        author={author}
        authorImage={authorImage}
        date={date}
        readingTime={readingTime}
      />
      <DetailsRelatedArticles posts={allPosts} currentSlug={slug} limit={3} />
      <CTA className="pt-20! md:pt-30! lg:pt-44!" />
    </>
  );
};

export default page;
