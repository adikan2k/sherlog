// One metric, day by day, with its normal range and the incidents opened on it (D-084).
// Every value comes from site/data/airline.json; nothing here moves.
import { airline, type Day, ends, metricLabel, spread, statusText, valueText } from "@/lib/airline";
import { count, dayLabel, share, shortDay } from "@/lib/format";

// The SVG's own drawing units, not figures shown to the reader. A phone gets its own,
// narrower drawing, so its labels stay a readable size instead of shrinking with the width.
const WIDE = { w: 820, h: 300, left: 64, font: 11, labels: 5 };
const NARROW = { w: 400, h: 260, left: 44, font: 13, labels: 3 };
const PAD = { right: 10, top: 20, bottom: 30 };
const TICKS = 4;

/** The smallest round step (1, 2, 2.5 or 5 times a power of ten) at least `raw`. */
function roundStep(raw: number): number {
  const mag = 10 ** Math.floor(Math.log10(raw));
  return ([1, 2, 2.5, 5, 10].find((f) => f * mag >= raw) ?? 10) * mag;
}

/** Index runs where `ok` holds: a gap in the data breaks the line and the band. */
function runs(n: number, ok: (i: number) => boolean): number[][] {
  const out: number[][] = [];
  let cur: number[] = [];
  for (let i = 0; i < n; i++) {
    if (ok(i)) cur.push(i);
    else if (cur.length) {
      out.push(cur);
      cur = [];
    }
  }
  if (cur.length) out.push(cur);
  return out;
}

type Size = typeof WIDE;
type Props = { days: Day[]; metric: string; at: number };

function Plot({ days, metric, at, size, className }: Props & { size: Size; className: string }) {
  const { w: W, h: H, left, font } = size;
  const rate = airline.metrics.find((m) => m.name === metric)?.change_as === "points";
  const pts = days.map((d) => d.metrics[metric]);
  const tallest = Math.max(...pts.flatMap((p) => [p.value ?? 0, p.high ?? 0]));
  const step = roundStep(tallest / TICKS);
  const top = step * Math.ceil(tallest / step);
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, k) => k * step);
  const x = (i: number) => left + (i * (W - left - PAD.right)) / (days.length - 1);
  const y = (v: number) => PAD.top + (1 - v / top) * (H - PAD.top - PAD.bottom);
  const half = (x(1) - x(0)) / 2;
  const wholePoints = Number.isInteger(Math.round(step * 1e4) / 100);
  const tick = (v: number) =>
    rate ? share(v, wholePoints ? 0 : 1) : size === NARROW && v >= 1000 ? `${v / 1000}k` : count(v);

  // The band is learned on the change from the usual level, so its low end can fall below
  // zero; a count or a rate cannot, so the drawing stops at zero.
  const band = runs(days.length, (i) => pts[i].low !== null && pts[i].high !== null)
    .map(
      (r) =>
        `M${r.map((i) => `${x(i).toFixed(1)},${y(pts[i].high!).toFixed(1)}`).join(" L")} L` +
        `${[...r]
          .reverse()
          .map((i) => `${x(i).toFixed(1)},${y(Math.max(0, pts[i].low!)).toFixed(1)}`)
          .join(" L")} Z`,
    )
    .join(" ");
  const lines = runs(days.length, (i) => pts[i].value !== null).map((r) =>
    r.map((i) => `${x(i).toFixed(1)},${y(pts[i].value!).toFixed(1)}`).join(" "),
  );
  const index = (day: string) => days.findIndex((d) => d.day === day);
  const incidents = airline.incidents
    .filter((inc) => inc.metric === metric)
    .map((inc) => ({ ...inc, from: index(inc.opened), to: index(inc.last) }))
    .filter((inc) => inc.from >= 0 && inc.to >= 0);
  const today = pts[at];
  const flip = x(at) > W * 0.6;
  const labelled = spread(size.labels, days.length);
  const [firstDay, lastDay] = ends(days);

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className={`w-full overflow-visible font-mono ${className}`}
      role="img"
      aria-label={`${metricLabel(metric)} each day from ${dayLabel(firstDay)} to ${dayLabel(lastDay)}. On ${dayLabel(
        days[at].day,
      )} it was ${valueText(metric, today.value)}, ${statusText(today.status)}.`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <line x1={left} x2={W - PAD.right} y1={y(t)} y2={y(t)} className="stroke-border/60" />
          <text x={left - 6} y={y(t) + font / 3} textAnchor="end" fontSize={font} className="fill-dim">
            {tick(t)}
          </text>
        </g>
      ))}
      {incidents.map((inc) => (
        <rect
          key={inc.id}
          x={x(inc.from) - half}
          y={PAD.top - 8}
          width={x(inc.to) - x(inc.from) + 2 * half}
          height={H - PAD.bottom - PAD.top + 8}
          className="fill-primary/10"
        />
      ))}
      <path d={band} className="fill-muted-foreground/20" />
      {lines.map((points) => (
        <polyline
          key={points}
          points={points}
          fill="none"
          className="stroke-foreground"
          strokeWidth={2}
          strokeLinejoin="round"
        />
      ))}
      {pts.map((p, i) => {
        if (p.status !== "moved" || p.value === null) return null;
        const paid = days[i].actions.some((a) => a.metric === metric && a.kind === "paid");
        return paid ? (
          <circle key={i} cx={x(i)} cy={y(p.value)} r={4.5} className="fill-primary" />
        ) : (
          <circle
            key={i}
            cx={x(i)}
            cy={y(p.value)}
            r={3.5}
            strokeWidth={2}
            className="fill-background stroke-primary"
          />
        );
      })}
      {days.map((d, i) =>
        d.fault === "double" && pts[i].status === "moved" ? (
          <g key={d.day} fontSize={font - 1} className="fill-primary">
            <text x={x(i)} y={H - PAD.bottom - 6} textAnchor="middle">
              ▲
            </text>
            <text
              x={x(i) + (x(i) > W * 0.8 ? -font : font)}
              y={H - PAD.bottom - 6}
              textAnchor={x(i) > W * 0.8 ? "end" : "start"}
            >
              planted
            </text>
          </g>
        ) : null,
      )}
      <line
        x1={x(at)}
        x2={x(at)}
        y1={PAD.top - 8}
        y2={H - PAD.bottom}
        className="stroke-foreground/50"
        strokeDasharray="3 4"
      />
      {today.value !== null && (
        <text
          x={x(at) + (flip ? -8 : 8)}
          y={Math.max(PAD.top + font, y(today.value) - 10)}
          textAnchor={flip ? "end" : "start"}
          fontSize={font + 1}
          fontWeight={600}
          className="fill-foreground"
        >
          {shortDay(days[at].day)} · {valueText(metric, today.value)}
        </text>
      )}
      {labelled.map((i) => (
        <text
          key={i}
          x={x(i)}
          y={H - 8}
          textAnchor={i === 0 ? "start" : i === days.length - 1 ? "end" : "middle"}
          fontSize={font}
          className="fill-dim"
        >
          {shortDay(days[i].day)}
        </text>
      ))}
    </svg>
  );
}

export function AirlineChart(props: Props) {
  return (
    <figure className="flex flex-col gap-4">
      <Plot {...props} size={WIDE} className="max-sm:hidden" />
      <Plot {...props} size={NARROW} className="sm:hidden" />
      <figcaption className="text-sm leading-relaxed text-muted-foreground">
        Grey band: the normal range for that weekday, learned from the weeks before (its
        thresholds were set on earlier months, never on these days). Filled dot: outside the range, and
        the model was paid to investigate. Ringed dot: outside the range, statistics only. Shaded:
        an open incident.
      </figcaption>
    </figure>
  );
}
