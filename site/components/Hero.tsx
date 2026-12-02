import { CountDown } from "@/components/CountDown";
import { buttonVariants } from "@/components/ui/button";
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
      <div>
        <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">
          {capital(r.alert.metric)} · week of {weekLabel(r.alert.week)} ·{" "}
          {capital(r.alert.dataset)}
        </p>
        <p className="mt-4 font-display text-[clamp(5.5rem,22vw,26rem)] leading-[0.8] font-black tracking-tight whitespace-nowrap tabular-nums [font-stretch:62%] lg:text-[clamp(5.5rem,17vw,26rem)]">
          <CountDown value={r.change} />
        </p>
      </div>
      <div className="flex max-w-2xl flex-col gap-8 lg:pb-4">
        <h1 className="text-xl leading-snug text-balance sm:text-2xl xl:text-3xl">
          {capital(r.alert.metric)} fell to {count(r.value)} against a usual{" "}
          {count(r.baseline)}. Is the number wrong, or did the business change? Sherlog finds
          out, proves it with SQL, and names the team that owns it.
        </h1>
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
        </div>
        <p className="font-mono text-xs leading-relaxed text-dim">
          Run {s.run_index} of {s.runs_total}, replayed as saved: the first run, so none was
          picked for looking good. {agreed} reached the same verdict, with{" "}
          {s.runs_confidence.join(" or ")} confidence.
        </p>
      </div>
    </section>
  );
}
