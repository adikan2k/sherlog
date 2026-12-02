import { buttonVariants } from "@/components/ui/button";
import type { Replay } from "@/lib/data";
import { capital, count, pct, weekLabel } from "@/lib/format";
import { cn } from "@/lib/utils";

export function Hero({ r }: { r: Replay }) {
  const s = r.source;
  const agreed =
    s.runs_agreeing === s.runs_total
      ? `All ${s.runs_total} runs`
      : `${s.runs_agreeing} of ${s.runs_total} runs`;
  return (
    <section className="mx-auto w-full max-w-6xl px-6 pt-14 pb-16 sm:pt-20">
      <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">
        {capital(r.alert.metric)} · week of {weekLabel(r.alert.week)} · {capital(r.alert.dataset)}
      </p>
      <p className="mt-4 font-display text-[clamp(5.5rem,24vw,17rem)] leading-[0.82] font-black tracking-tight tabular-nums [font-stretch:62%]">
        {pct(r.change)}
      </p>
      <h1 className="mt-8 max-w-2xl text-xl leading-snug text-balance sm:text-2xl">
        {capital(r.alert.metric)} fell to {count(r.value)} against a usual {count(r.baseline)}.
        Is the number wrong, or did the business change? Sherlog finds out, proves it with SQL,
        and names the team that owns it.
      </h1>
      <div className="mt-8 flex flex-wrap gap-3">
        <a href="#replay" className={cn(buttonVariants({ size: "lg" }), "px-4")}>
          Replay the investigation
        </a>
        <a href="#verdict" className={cn(buttonVariants({ variant: "outline", size: "lg" }), "px-4")}>
          Read the verdict
        </a>
      </div>
      <p className="mt-8 max-w-2xl font-mono text-xs leading-relaxed text-dim">
        Run {s.run_index} of {s.runs_total}, replayed as saved: the first run, so none was
        picked for looking good. {agreed} reached the same verdict, with{" "}
        {s.runs_confidence.join(" or ")} confidence.
      </p>
    </section>
  );
}
