import Link from "next/link";

import { CountDown } from "@/components/CountDown";
import { buttonVariants } from "@/components/ui/button";
import { wrongStory } from "@/lib/airline";
import type { Replay } from "@/lib/data";
import { capital, count, weekLabel } from "@/lib/format";
import { cn } from "@/lib/utils";

export function Hero({ r }: { r: Replay }) {
  const s = r.source;
  const agreed =
    s.runs_agreeing === s.runs_total
      ? `All ${s.runs_total} runs`
      : `${s.runs_agreeing} of ${s.runs_total} runs`;
  return (
    <section className="page-width grid gap-x-16 gap-y-10 pt-14 pb-20 sm:pt-20 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-end">
      {/* A container, so the number below can be capped by this column's width (F-037). */}
      <div className="@container">
        <p className="mb-8 max-w-xl text-xl leading-snug text-balance text-foreground sm:text-2xl">
          An AI on-call analyst. When a business number moves, it finds out why.
        </p>
        <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">
          {capital(r.alert.metric)} · week of {weekLabel(r.alert.week)} ·{" "}
          {capital(r.alert.dataset)}
        </p>
        <p className="mt-4 font-display text-[clamp(5.5rem,min(22vw,34cqi),26rem)] leading-[0.8] font-black tracking-tight whitespace-nowrap tabular-nums [font-stretch:62%] lg:text-[clamp(5.5rem,min(17vw,34cqi),26rem)]">
          {r.times === null ? (
            <CountDown value={r.change} />
          ) : (
            <CountDown value={r.times} unit="times" />
          )}
        </p>
      </div>
      <div className="flex max-w-2xl flex-col gap-8 lg:pb-4">
        <div className="flex flex-col gap-4">
          <h1 className="text-2xl leading-snug text-balance text-foreground sm:text-3xl">
            {capital(r.alert.metric)} {r.change < 0 ? "fell" : "rose"} to {count(r.value)} against
            a usual{" "}
            {count(r.baseline)}.
          </h1>
          <p className="max-w-xl text-base leading-relaxed text-muted-foreground sm:text-lg">
            Is the number wrong, or did the business change? Sherlog checks the data first, tests
            each explanation with SQL, and names the team that should look.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <a href="#replay" className={cn(buttonVariants({ size: "lg" }), "px-4")}>
            Replay the investigation
          </a>
          <a
            href="#verdict"
            className={cn(buttonVariants({ variant: "outline", size: "lg" }), "px-4")}
          >
            Read the verdict
          </a>
          {wrongStory && (
            <Link
              href={`/airline/#${wrongStory.day}`}
              className={cn(buttonVariants({ variant: "outline", size: "lg" }), "px-4")}
            >
              See a case it got wrong
            </Link>
          )}
        </div>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {r.real
            ? "A real event in real data. "
            : "Simulated: this change was planted in real data, so the right answer is known. "}
          A selected development case: run {s.run_index} of {s.runs_total}, replayed as saved;{" "}
          {agreed.toLowerCase()} reached the same verdict.{" "}
          <a href="#why-this-story" className="text-primary hover:underline">
            Why this story?
          </a>
        </p>
      </div>
    </section>
  );
}
