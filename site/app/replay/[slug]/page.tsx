// The other stories (D-081), one static page each. The first is the home page.
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ReplayPage } from "@/components/ReplayPage";
import { replays } from "@/lib/data";

export const dynamicParams = false;

export function generateStaticParams() {
  return replays.slice(1).map((r) => ({ slug: r.slug }));
}

export async function generateMetadata({
  params,
}: PageProps<"/replay/[slug]">): Promise<Metadata> {
  const { slug } = await params;
  const r = replays.find((x) => x.slug === slug);
  return { title: r ? `${r.name} · Sherlog` : "Sherlog" };
}

export default async function StoryPage({ params }: PageProps<"/replay/[slug]">) {
  const { slug } = await params;
  const r = replays.find((x) => x.slug === slug);
  if (!r) notFound();
  return <ReplayPage key={r.slug} r={r} />;
}
