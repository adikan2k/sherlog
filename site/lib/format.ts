// How numbers from site/data are written on the page. Formatting only: no number is
// created here.
const MINUS = "−";

function signed(x: number, digits: number): string {
  const body = Math.abs(x).toFixed(digits);
  if (Number(body) === 0) return body;
  return (x < 0 ? MINUS : "+") + body;
}

/** -0.473 -> "−47.3%" */
export const pct = (x: number, digits = 1) => `${signed(x * 100, digits)}%`;

/** 11.51 -> "11.5\u00d7" */
export const times = (x: number) => `${x.toFixed(1)}\u00d7`;

/** 0.012 -> "+1.2 points" */
export const points = (x: number) => `${signed(x * 100, 1)} points`;

/** 0.86 -> "0.86" */
export const score = (x: number) => x.toFixed(2);

/** 0.01 -> "+0.01" */
export const diff = (x: number) => signed(x, 2);

/** 0.007 -> "$0.007"; 0 -> "$0" */
export const usd = (x: number) => (x === 0 ? "$0" : `$${Number(x.toPrecision(2))}`);

/** 1796 -> "1,796" */
export const count = (x: number) => x.toLocaleString("en-US", { maximumFractionDigits: 0 });

/** One value of a saved query row: 56350.310000002 -> "56,350.31"; null -> "–"; text as is. */
export const cell = (v: string | number | null) =>
  v === null
    ? "\u2013"
    : typeof v === "number"
      ? v.toLocaleString("en-US", { maximumFractionDigits: 2 })
      : v;

/** "2018-05-21" -> "21 May 2018" */
export const weekLabel = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });

/** "2018-05-21" -> "May 2018" */
export const monthLabel = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });

/** 2689.4 -> "2.7 s"; 9.2 -> "9 ms" */
export const duration = (ms: number) =>
  ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`;

/** 52.65 -> "53 s"; 1.64 -> "1.6 s" (D-089: the rules' and Sherlog's times) */
export const secs = (s: number) => (s < 10 ? `${s.toFixed(1)} s` : `${Math.round(s)} s`);

/** "olist" -> "Olist" */
export const capital = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** 0.172 -> "17.2%" (a level, not a change: no sign) */
export const share = (x: number, digits = 1) => `${(x * 100).toFixed(digits)}%`;

/** "2022-12-27" -> "Tue 27 Dec 2022" */
export const dayLabel = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });

/** "2022-12-27" -> "27 Dec" */
export const shortDay = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    timeZone: "UTC",
  });

/** A score's name as the reports write it -> plain words for the site (D-085). */
export const scoreName = (s: string) =>
  ({ "cause type": "Kind of cause", "where top 1": "Where (top pick)", owner: "Owner" })[s] ?? capital(s);

/** A paired difference in words: a lead only when its whole interval is on one side of zero
 * (the free-SQL review, M3). */
export const standing = (d: { low: number; high: number }) =>
  d.low > 0 ? "leads" : d.high < 0 ? "trails" : "is not clearly ahead or behind";
