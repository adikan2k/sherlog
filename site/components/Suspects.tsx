import { StrikeOnScroll } from "@/components/StrikeOnScroll";
import type { Suspect } from "@/lib/data";
import { cn } from "@/lib/utils";

const TAG: Record<Suspect["state"], string> = {
  struck: "ruled out",
  open: "left open",
  supported: "supported",
};

export function Suspects({ items }: { items: Suspect[] }) {
  return (
    <StrikeOnScroll>
    <ol className="flex flex-col divide-y divide-border border-y border-border">
      {items.map((s, i) => (
        <li
          key={i}
          className="grid gap-3 py-6 sm:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] sm:gap-10"
        >
          <div className="flex flex-col gap-2">
            <p className="flex flex-wrap gap-2 font-mono text-[11px] tracking-wider uppercase">
              {s.by === "code" ? (
                <span className="rounded-sm border border-border px-1.5 py-0.5 text-dim">
                  code&apos;s check
                </span>
              ) : (
                <span className="rounded-sm border border-border px-1.5 py-0.5 text-dim">
                  the agent&apos;s hypothesis
                </span>
              )}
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
                "font-display text-2xl leading-tight font-bold text-balance [font-stretch:85%] sm:text-3xl",
                s.state === "struck" && "text-muted-foreground",
                s.state === "open" && "text-muted-foreground",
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
          <p className="self-end text-sm leading-relaxed text-muted-foreground sm:pb-1">
            {s.reason}
          </p>
        </li>
      ))}
    </ol>
    </StrikeOnScroll>
  );
}
