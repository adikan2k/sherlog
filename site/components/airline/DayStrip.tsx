"use client";

// One mark per day of the replay; picking one moves the simulated clock (D-084).
// Arrow keys, Home and End move between days, as in any radio group.
import { useRef } from "react";

import { columns, type Day } from "@/lib/airline";
import { dayLabel, shortDay } from "@/lib/format";
import { cn } from "@/lib/utils";

function summary(d: Day): string {
  const paid = d.actions.filter((a) => a.kind === "paid").length;
  const moved = Object.values(d.metrics).filter((m) => m.status === "moved").length;
  if (paid) return `${paid} paid investigation${paid > 1 ? "s" : ""}`;
  if (moved) return `${moved} metric${moved > 1 ? "s" : ""} outside the normal range`;
  return "quiet";
}

export function DayStrip({
  days,
  at,
  onPick,
}: {
  days: Day[];
  at: number;
  onPick: (i: number) => void;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const move = (i: number) => {
    const next = Math.min(days.length - 1, Math.max(0, i));
    onPick(next);
    refs.current[next]?.focus();
  };
  const keys: Record<string, () => void> = {
    ArrowLeft: () => move(at - 1),
    ArrowDown: () => move(at - 1),
    ArrowRight: () => move(at + 1),
    ArrowUp: () => move(at + 1),
    Home: () => move(0),
    End: () => move(days.length - 1),
  };
  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border bg-card p-4">
      <div className="flex justify-between font-mono text-[11px] tracking-wider text-dim uppercase">
        <span>{shortDay(days[0].day)}</span>
        <span>{days.length} days</span>
        <span>{shortDay(days[days.length - 1].day)}</span>
      </div>
      <div
        role="radiogroup"
        aria-label="Day of the replay"
        className="grid h-10 items-stretch gap-[2px]"
        style={{ gridTemplateColumns: columns(days.length) }}
        onKeyDown={(e) => {
          const go = keys[e.key];
          if (go) {
            e.preventDefault();
            go();
          }
        }}
      >
        {days.map((d, i) => {
          const paid = d.actions.some((a) => a.kind === "paid");
          const moved = Object.values(d.metrics).some((m) => m.status === "moved");
          return (
            <button
              key={d.day}
              ref={(el) => {
                refs.current[i] = el;
              }}
              type="button"
              role="radio"
              aria-checked={i === at}
              aria-label={`${dayLabel(d.day)}: ${summary(d)}`}
              tabIndex={i === at ? 0 : -1}
              onClick={() => onPick(i)}
              className="group flex h-full items-end outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              <span
                className={cn(
                  "block h-full w-full rounded-[1px]",
                  paid ? "bg-primary" : moved ? "bg-primary/35" : "bg-border",
                  i === at && "ring-2 ring-foreground ring-offset-2 ring-offset-card",
                  i !== at && "group-hover:opacity-70",
                )}
              />
            </button>
          );
        })}
      </div>
      <div className="flex flex-wrap gap-x-5 gap-y-1 font-mono text-[11px] tracking-wider text-dim uppercase">
        <span>
          <span className="mr-1.5 inline-block size-2 rounded-[1px] bg-primary/35" aria-hidden />
          outside the range
        </span>
        <span className="text-primary">
          <span className="mr-1.5 inline-block size-2 rounded-[1px] bg-primary" aria-hidden />
          paid investigation
        </span>
      </div>
    </div>
  );
}
