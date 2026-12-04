// One saved investigation, replayed (D-078, D-081). Every number comes from site/data,
// written by scripts/export_site_data.py.
import { Hero } from "@/components/Hero";
import { InvestigationLog } from "@/components/InvestigationLog";
import { MetricGraph } from "@/components/MetricGraph";
import { RulesCard } from "@/components/RulesCard";
import { ScoreStrip } from "@/components/ScoreStrip";
import { Section } from "@/components/Section";
import { StorySwitcher } from "@/components/StorySwitcher";
import { Suspects } from "@/components/Suspects";
import { Verdict } from "@/components/Verdict";
import { chosen, type Replay, scoreboard } from "@/lib/data";

export function ReplayPage({ r }: { r: Replay }) {
  return (
    <main className="flex flex-col">
      <StorySwitcher current={r.slug} />
      <Hero r={r} />
      <Section id="replay" label="The investigation" title="What moved, and what Sherlog did">
        <RulesCard r={r} />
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
        <p id="why-this-story" className="mt-10 max-w-3xl scroll-mt-8 text-sm leading-relaxed text-muted-foreground">
          <b className="font-semibold text-foreground">Why this story?</b> It was chosen because
          Sherlog got it right, with {r.source.runs_confidence.join(" or ")} confidence: it is one
          of the {chosen.right} of {chosen.total} development cases, the set its thresholds were
          tuned on, that every run got fully right with high confidence. The scores above are on
          sealed cases it never saw while it was built.
        </p>
      </Section>
    </main>
  );
}
