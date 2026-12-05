// The airline page's only data: site/data/airline.json, written by
// scripts/export_airline_data.py from one saved replay run (D-084). Nothing here is typed.
import airlineJson from "@/data/airline.json";
import type { Agreement } from "@/lib/data";
import { count, share } from "@/lib/format";

export type Verdict = "right" | "wrong" | "not scored" | "false alarm";
export type Tally = Record<Verdict, number>;

export type Action = {
  metric: string;
  incident: string;
  kind: "paid" | "statistics";
  reason: string;
  status: string;
  cause: string;
  abstained: boolean;
  pairs: string[];
  owner: string | null;
  verdict: Verdict | null;
  expected: string | null;
  draft: string | null;
  what_changed: string | null;
  tool_calls: number;
  validity: number | null;
  usd: number;
  seconds: number;
  // D-089: on a paid action, the statistics-only answer for the same day and metric
  statistics: { cause: string; owner: string | null; verdict: Verdict | null; seconds: number } | null;
  agreement: { kind: Agreement } | null;
};

export type DayMetric = {
  value: number | null;
  low: number | null;
  high: number | null;
  status: string;
};

export type Day = {
  day: string;
  weekday: string;
  rows: number;
  load_status: string;
  fault: string | null;
  metrics: Record<string, DayMetric>;
  incidents: { id: string; metric: string; state: string }[];
  actions: Action[];
  log: string[];
};

export type Airline = {
  run: {
    id: string;
    days: number;
    investigations: number;
    usd: number;
    model_calls: number;
    seconds: number;
    per_paid_usd: number | null;
    per_paid_seconds: number | null;
    faults: { skip_days: string[]; double_days: string[] };
  };
  metrics: { name: string; label: string; change_as: "points" | "relative" }[];
  days: Day[];
  incidents: { id: string; metric: string; opened: string; last: string; paid: number }[];
  stories: { day: string; metric: string; title: string; text: string }[];
  tally: Tally;
  tally_paid: Tally;
  statistics: { run: string; tally: Tally } | null;
};

export const airline = airlineJson as Airline;

/** The first story day whose paid investigation was scored wrong: the site's "a case it got
 * wrong". Found in the saved run, never typed. */
export const wrongStory = airline.stories.find((s) =>
  airline.days
    .find((d) => d.day === s.day)
    ?.actions.some((a) => a.metric === s.metric && a.kind === "paid" && a.verdict === "wrong"),
);

/** A metric's value in its own units: a share for a rate, a count for a count. */
export function valueText(metric: string, v: number | null): string {
  if (v === null) return "n/a";
  const m = airline.metrics.find((x) => x.name === metric);
  return m?.change_as === "points" ? share(v) : count(v);
}

/** The metric's label, as the export wrote it. */
export const metricLabel = (metric: string) =>
  airline.metrics.find((x) => x.name === metric)?.label ?? metric;

/** The day's band verdict in plain words. */
export function statusText(status: string): string {
  if (status === "moved") return "outside its normal range";
  if (status === "no_real_change") return "inside its normal range";
  return "too little history to judge";
}

/** `n` indexes spread evenly over `length` items, first and last included. */
export const spread = (n: number, length: number) =>
  Array.from({ length: n }, (_, k) => Math.round((k * (length - 1)) / (n - 1)));

/** The first and last day of a list of days. */
export const ends = (days: Day[]) => [days[0].day, days[days.length - 1].day] as const;

/** A CSS grid of `n` equal columns. */
export const columns = (n: number) => `repeat(${n}, minmax(0, 1fr))`;
