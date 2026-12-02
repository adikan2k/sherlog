// One saved investigation, replayed (D-078, D-081). Every number comes from site/data,
// written by scripts/export_site_data.py.
import { Hero } from "@/components/Hero";
import { InvestigationLog } from "@/components/InvestigationLog";
import { MetricGraph } from "@/components/MetricGraph";
import { ScoreStrip } from "@/components/ScoreStrip";
import { Section } from "@/components/Section";
import { StorySwitcher } from "@/components/StorySwitcher";
import { Suspects } from "@/components/Suspects";
import { Verdict } from "@/components/Verdict";
import { type Replay, scoreboard } from "@/lib/data";

export function ReplayPage({ r }: { r: Replay }) {
  return (
    <main className="flex flex-col">
      <StorySwitcher current={r.slug} />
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
