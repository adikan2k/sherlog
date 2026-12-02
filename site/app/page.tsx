// The home page replays run 1 of the truckers' strike case as saved (D-078). Every number
// comes from site/data, written by scripts/export_site_data.py.
import { Hero } from "@/components/Hero";
import { InvestigationLog } from "@/components/InvestigationLog";
import { MetricGraph } from "@/components/MetricGraph";
import { ScoreStrip } from "@/components/ScoreStrip";
import { Suspects } from "@/components/Suspects";
import { Verdict } from "@/components/Verdict";
import { replay, scoreboard } from "@/lib/data";

function Section({
  id,
  label,
  title,
  children,
}: {
  id?: string;
  label: string;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section id={id} className="page-width scroll-mt-8 py-16">
      <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">{label}</p>
      <h2 className="mt-3 mb-10 font-display text-4xl leading-none font-bold [font-stretch:75%] sm:text-5xl xl:text-6xl">
        {title}
      </h2>
      {children}
    </section>
  );
}

export default function Home() {
  const r = replay;
  return (
    <main className="flex flex-col">
      <Hero r={r} />
      <Section id="replay" label="The investigation" title="What moved, and what Sherlog did">
        <div className="grid gap-12 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] xl:gap-16">
          <div className="lg:sticky lg:top-8 lg:self-start">
            <MetricGraph r={r} />
          </div>
          <InvestigationLog r={r} />
        </div>
      </Section>
      <Section label="The suspects" title="Every theory, and why it fell">
        <Suspects items={r.suspects} />
      </Section>
      <Section id="verdict" label="The verdict" title="What changed, and who owns it">
        <Verdict r={r} />
      </Section>
      <Section label="The scoreboard" title="How often it is right">
        <ScoreStrip s={scoreboard} />
      </Section>
    </main>
  );
}
