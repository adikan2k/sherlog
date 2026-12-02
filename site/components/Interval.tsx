import type { Interval as IntervalData } from "@/lib/data";
import { diff, score } from "@/lib/format";
import { cn } from "@/lib/utils";

/** A mean with its 95% interval, as the result reports print it. */
export function Interval({
  v,
  signed = false,
  strong = false,
}: {
  v: IntervalData;
  signed?: boolean;
  strong?: boolean;
}) {
  if (!v) return <span className="text-dim">n/a</span>;
  const f = signed ? diff : score;
  return (
    <span className="whitespace-nowrap">
      <span className={cn("tabular-nums", strong && "font-semibold text-foreground")}>
        {f(v.mean)}
      </span>{" "}
      <span className="text-xs text-dim tabular-nums">
        [{f(v.low)}, {f(v.high)}]
      </span>
      {v.n !== undefined && <span className="text-xs text-dim"> of {v.n}</span>}
    </span>
  );
}
