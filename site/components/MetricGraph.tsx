import type { Replay } from "@/lib/data";
import { capital, count, monthLabel, weekLabel } from "@/lib/format";

// The SVG's own drawing units, not figures shown to the reader.
const W = 640;
const H = 300;
const PAD = { left: 8, right: 8, top: 28, bottom: 32 };

export function MetricGraph({ r }: { r: Replay }) {
  const points = r.series.filter((p) => p.value !== null) as { week: string; value: number }[];
  const top = Math.max(...points.map((p) => p.value)) * 1.1;
  const x = (i: number) => PAD.left + (i * (W - PAD.left - PAD.right)) / (points.length - 1);
  const y = (v: number) => PAD.top + (1 - v / top) * (H - PAD.top - PAD.bottom);
  const line = points.map((p, i) => `${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const at = points.findIndex((p) => p.week === r.alert.week);
  const sameMonday = r.event.start === r.alert.week;
  const metric = capital(r.alert.metric);
  return (
    <figure className="flex flex-col gap-4">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full overflow-visible"
        role="img"
        aria-label={`${metric} each week, falling to ${count(r.value)} in the week of ${weekLabel(r.alert.week)}`}
      >
        <line
          x1={PAD.left}
          x2={W - PAD.right}
          y1={y(r.baseline)}
          y2={y(r.baseline)}
          className="stroke-border"
          strokeDasharray="4 4"
        />
        <text x={PAD.left} y={y(r.baseline) - 8} className="fill-dim font-mono text-[11px]">
          usual: {count(r.baseline)}
        </text>
        <line
          x1={x(at)}
          x2={x(at)}
          y1={PAD.top - 12}
          y2={H - PAD.bottom}
          className="stroke-primary/60"
          strokeDasharray="2 4"
        />
        <polyline
          points={line}
          fill="none"
          className="stroke-foreground"
          strokeWidth={2}
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        <circle cx={x(at)} cy={y(points[at].value)} r={5} className="fill-primary" />
        <text
          x={x(at)}
          y={y(points[at].value) + 22}
          textAnchor="middle"
          className="fill-primary font-mono text-[12px] font-semibold"
        >
          {count(points[at].value)}
        </text>
        <text
          x={x(at)}
          y={PAD.top - 18}
          textAnchor="middle"
          className="fill-primary font-mono text-[11px]"
        >
          {sameMonday ? `alert week · ${r.event.name} begins` : "alert week"}
        </text>
        <text x={PAD.left} y={H - 8} className="fill-dim font-mono text-[11px]">
          {monthLabel(points[0].week)}
        </text>
        <text x={W - PAD.right} y={H - 8} textAnchor="end" className="fill-dim font-mono text-[11px]">
          {monthLabel(points[points.length - 1].week)}
        </text>
      </svg>
      <figcaption className="text-sm leading-relaxed text-muted-foreground">
        Weekly {r.alert.metric}, {r.series_weeks.before} weeks before the alert and{" "}
        {r.series_weeks.after} after, computed by Sherlog&apos;s own code over the{" "}
        {capital(r.alert.dataset)} database.{" "}
        {sameMonday
          ? `The alert week and the start of the ${r.event.name} fall on the same Monday, ${weekLabel(r.event.start)}.`
          : `The ${r.event.name} began on ${weekLabel(r.event.start)}.`}{" "}
        <span className="text-dim">Date source: {r.event.source}.</span>
      </figcaption>
    </figure>
  );
}
