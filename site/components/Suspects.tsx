import { Evidence } from "@/components/Evidence";
import { StrikeOnScroll } from "@/components/StrikeOnScroll";
import type { Suspect } from "@/lib/data";
import { cn } from "@/lib/utils";

const TAG: Record<Suspect["state"], string> = {
  struck: "ruled out",
  open: "left open",
  passed: "passed its test, not the answer",
  supported: "supported",
};

export function Suspects({ items }: { items: Suspect[] }) {
  return (
    <StrikeOnScroll>
    <ol className="flex flex-col divide-y divide-border border-y border-border">
      {items.map((s, i) => (
        <li
          key={i}
          className="grid gap-3 py-8 sm:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] sm:gap-10 lg:grid-cols-[minmax(0,40rem)_minmax(0,1fr)] lg:gap-12 lg:py-10 2xl:grid-cols-[minmax(0,52rem)_minmax(0,1fr)]"
        >
          <div className="flex flex-col gap-2">
            <p className="flex flex-wrap gap-2 font-mono text-[11px] tracking-wider uppercase">
              <span className="rounded-sm border border-border px-1.5 py-0.5 text-dim">
                {s.by === "code" ? "code\u2019s" : "the agent\u2019s"} {s.kind}
                {s.kind === "hypothesis" && <span className="normal-case"> · {s.id}</span>}
              </span>
              <span
                className={cn(
                  "px-1.5 py-0.5",
                  s.state === "supported" ? "text-primary" : "text-dim",
                )}
              >
                {TAG[s.state]}
              </span>
            </p>
            <p
              data-accent={s.state === "supported" ? "" : undefined}
              className={cn(
                "font-display text-2xl leading-tight font-bold text-balance [font-stretch:85%] sm:text-3xl lg:text-4xl 2xl:text-5xl",
                s.state === "struck" && "text-muted-foreground",
                s.state === "open" && "text-muted-foreground",
                s.state === "passed" && "text-foreground",
                s.state === "supported" && "text-primary",
              )}
            >
              {s.state === "struck" ? (
                <span data-strike="" className="text-foreground/70">
                  <span className="text-muted-foreground">{s.title}</span>
                </span>
              ) : (
                s.title
              )}
            </p>
          </div>
          <div className="flex max-w-xl flex-col gap-3 self-end sm:pb-1">
            <p className="text-base leading-relaxed text-muted-foreground lg:text-lg">{s.reason}</p>
            {s.evidence && <Evidence e={s.evidence} />}
          </div>
        </li>
      ))}
    </ol>
    </StrikeOnScroll>
  );
}
