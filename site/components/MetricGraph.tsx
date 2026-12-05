import { DrawnLine } from "@/components/DrawnLine";
import type { Replay } from "@/lib/data";
import { capital, count, monthLabel, weekLabel } from "@/lib/format";

// The SVG's own drawing units, not figures shown to the reader.
const W = 640;
const H = 300;
const PAD = { left: 8, right: 8, top: 28, bottom: 32 };
// A phone draws the labels larger (the max-sm sizes below); a monospace letter is
// about this share of its size wide. Both only decide where a label goes.
const PHONE = { week: 18, value: 24 };
const LETTER = 0.6;
// A halo in the page colour, so a label stays readable where a line runs behind it.
const HALO = "stroke-background [paint-order:stroke] [stroke-linejoin:round] [stroke-width:0.4em]";

/** Centred on `at` when the label fits inside the drawing, else flush to the near edge. */
function place(at: number, letters: number, size: number) {
  const half = (letters * size * LETTER) / 2;
  if (at + half > W - PAD.right) return { x: W - PAD.right, anchor: "end" as const };
  if (at - half < PAD.left) return { x: PAD.left, anchor: "start" as const };
  return { x: at, anchor: "middle" as const };
}

export function MetricGraph({ r }: { r: Replay }) {
  const points = r.series.filter((p) => p.value !== null) as { week: string; value: number }[];
  const top = Math.max(...points.map((p) => p.value)) * 1.1;
  const x = (i: number) => PAD.left + (i * (W - PAD.left - PAD.right)) / (points.length - 1);
  const y = (v: number) => PAD.top + (1 - v / top) * (H - PAD.top - PAD.bottom);
  const line = points.map((p, i) => `${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const at = points.findIndex((p) => p.week === r.alert.week);
  const event = r.event;
  const sameMonday = event !== null && event.start === r.alert.week;
  const metric = capital(r.alert.metric);
  const direction = r.change < 0 ? "falling" : "rising";
  const weekText = sameMonday ? `alert week · ${event.name} begins` : "alert week";
  const week = place(x(at), weekText.length, PHONE.week);
  // The value sits beside the alert line, not on it: under its point after a fall and over
  // it after a rise, which is the side the line has just left. A point too low to have room
  // underneath gets its value level with it instead, clear of the month labels.
  const valueText = count(points[at].value);
  const py = y(points[at].value);
  const fits = x(at) - 10 - valueText.length * PHONE.value * LETTER >= PAD.left;
  const roomUnder = py + 22 + PHONE.value / 2 < H - PAD.bottom;
  const value = {
    x: x(at) + (fits ? -10 : 10),
    anchor: fits ? ("end" as const) : ("start" as const),
    y: r.change > 0 ? py - 12 : roomUnder ? py + 22 : py + 4,
  };
  return (
    <figure className="flex flex-col gap-4">
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full overflow-visible"
        role="img"
        aria-label={`${metric} each week, ${direction} to ${count(r.value)} in the week of ${weekLabel(r.alert.week)}`}
      >
        <line
          x1={PAD.left}
          x2={W - PAD.right}
          y1={y(r.baseline)}
          y2={y(r.baseline)}
          className="stroke-border"
          strokeDasharray="4 4"
        />
        <line
          x1={x(at)}
          x2={x(at)}
          y1={PAD.top - 12}
          y2={H - PAD.bottom}
          className="stroke-primary/60"
          strokeDasharray="2 4"
        />
        <DrawnLine points={line} cx={x(at)} cy={y(points[at].value)} />
        <text x={PAD.left} y={y(r.baseline) - 8} className={`fill-dim font-mono text-[11px] max-sm:text-[22px] ${HALO}`}>
          usual: {count(r.baseline)}
        </text>
        <text
          x={value.x}
          y={value.y}
          textAnchor={value.anchor}
          className={`fill-primary font-mono text-[12px] font-semibold max-sm:text-[24px] ${HALO}`}
        >
          {valueText}
        </text>
        <text
          x={week.x}
          y={PAD.top - 18}
          textAnchor={week.anchor}
          className={`fill-primary font-mono text-[11px] max-sm:text-[18px] ${HALO}`}
        >
          {weekText}
        </text>
        <text x={PAD.left} y={H - 8} className={`fill-dim font-mono text-[11px] max-sm:text-[22px] ${HALO}`}>
          {monthLabel(points[0].week)}
        </text>
        <text x={W - PAD.right} y={H - 8} textAnchor="end" className={`fill-dim font-mono text-[11px] max-sm:text-[22px] ${HALO}`}>
          {monthLabel(points[points.length - 1].week)}
        </text>
      </svg>
      <figcaption className="text-sm leading-relaxed text-muted-foreground">
        Weekly {r.alert.metric}, {r.series_weeks.before} weeks before the alert and{" "}
        {r.series_weeks.after} after where the data reaches, computed by Sherlog&apos;s own code
        over {event ? "the" : "a copy of the"} {capital(r.alert.dataset)} database
        {event ? "." : " with the simulated change planted in it."}{" "}
        {event &&
          (sameMonday
            ? `The alert week and the start of the ${event.name} fall on the same Monday, ${weekLabel(event.start)}.`
            : `The ${event.name} began on ${weekLabel(event.start)}.`)}{" "}
        {event && <span className="text-dim">Date source: {event.source}.</span>}
      </figcaption>
    </figure>
  );
}
