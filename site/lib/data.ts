// The site's only data: the three files scripts/export_site_data.py writes (D-078).
// Pages read numbers from here and never type them.
import failuresJson from "@/data/failures.json";
import replaysJson from "@/data/replays.json";
import scoreboardJson from "@/data/scoreboard.json";

export type Interval = { mean: number; low: number; high: number; n?: number } | null;

export type LogLine = { kind: "stage" | "call" | "note"; text: string; ms: number | null };

export type Suspect = {
  id: string;
  title: string;
  by: "code" | "agent";
  kind: "check" | "hypothesis";
  state: "struck" | "open" | "passed" | "supported";
  reason: string;
  evidence: SuspectEvidence | null;
};

// D-094: the saved put-it-back test behind a theory's reason, shown on request.
export type SuspectEvidence = {
  id: string;
  label: string;
  function: string;
  queries: { sql: string; columns: string[]; rows: (string | number | null)[][]; more: number }[];
  result: {
    observed: number | null;
    restored: number | null;
    baseline: number | null;
    restored_change: number | null;
  };
};

export type Replay = {
  slug: string;
  name: string;
  real: boolean; // a real event; false when the change was planted in real data
  source: {
    case: string;
    split: string;
    run_file: string;
    trace_file: string;
    run_index: number;
    runs_total: number;
    runs_agreeing: number;
    runs_confidence: string[];
  };
  alert: { dataset: string; metric: string; week: string };
  change: number;
  times: number | null; // value over usual, when the rise is too big for a percentage
  value: number;
  baseline: number;
  baseline_weeks: number;
  series: { week: string; value: number | null }[];
  series_weeks: { before: number; after: number };
  event: { name: string; start: string; source: string } | null;
  log: LogLine[];
  suspects: Suspect[];
  verdict: {
    cause_type: string;
    number: "right" | "wrong" | "redefined";
    label: string;
    text: string;
    owners: string[];
    routing_reason: string;
    confidence: string;
  };
  message: string;
  counts: { checks: number; checks_passed: number; tool_calls: number; loop_steps: number };
  // D-089: what the rules alone said, first; times from the run's own trace (null: not real)
  rules: {
    cause_type: string | null;
    label: string;
    segment: string | null;
    owner: string | null;
    seconds: number | null;
  };
  agreement: { kind: Agreement; text: string };
  seconds: number | null; // Sherlog's whole log
};

export type Agreement = "agrees" | "overrules" | "no answer";

export type Replays = {
  // the cases every run got fully right with high confidence, which the stories come from
  chosen: { right: number; total: number; split: string; runs: number };
  replays: Replay[];
  credits: { name: string; licence: string }[];
};

export type ScoreRow = {
  row: string;
  label: string;
  what: string;
  cause: Interval;
  where: Interval;
  owner: Interval;
  triage: Interval;
  usd: number | null;
  validity: Interval;
  blind: boolean;
  source: string;
};

export type Scoreboard = {
  target: { value: number; source: string };
  cases: { heldout: number; transfer: number };
  rows: ScoreRow[];
  paired: {
    against: string;
    against_label: string;
    score: string;
    mean: number;
    low: number;
    high: number;
    claimable: boolean;
  }[];
  kinds: {
    row: string;
    label: string;
    triage: Interval;
    false_alarms: Interval;
    missed_changes: Interval;
    bug_as_business: Interval;
    business_as_bug: Interval;
  }[];
  transfer: { row: string; label: string; olist: Interval; transfer: Interval }[];
  latency: { median_s: number | null; p95_s: number | null; source: string };
  sources: string[];
  v2: V2;
  v3: V3;
  v4: V4;
};

// D-086: the fair test for the model, where only a messily written note settles the answer.
export type V2 = {
  target: { value: number; source: string };
  cases: number;
  met: boolean;
  guard_met: boolean;
  owner_diff: { mean: number; low: number; high: number };
  rows: {
    row: string;
    label: string;
    cause: Interval;
    where: Interval;
    owner: Interval;
    misled: Interval;
    earned: Interval;
    lucky: Interval;
    usd: number | null;
  }[];
  families: { family: string; cases: number; owner: Record<string, number | null> }[];
  split: Record<"noticed" | "missed", { cases: number; mean: number; low: number; high: number }>;
  split_top_segment: Record<
    "noticed" | "missed",
    { cases: number; mean: number; low: number; high: number }
  >;
  named_wrong: { agent: number | null; b1plus: number | null; mean: number; low: number; high: number };
  flaw: string;
  by_top_segment: { owner: number | null; mean: number; low: number; high: number };
  // D-088: the plain SQL agent, one run on these cases; its reading applied by code
  free_sql: {
    reading: "structure wins" | "as well" | "loss" | "mixed";
    vs_agent: Record<"where" | "owner", { mean: number; low: number; high: number }>;
    named_wrong: Record<"free_sql" | "agent" | "b1plus", number | null>;
    validity: number | null;
  };
  sources: string[];
};

// D-091: who picks the columns to scan, the model or code; its reading applied by code
type Diff = { mean: number; low: number; high: number; n: number };
export type V3 = {
  reading: "pick beats scan" | "pick ties scan" | "scan beats pick";
  target: { value: number; source: string };
  cases: number;
  primary: Diff;
  hand_guard: Diff & { met: boolean };
  quiet_guard: { pick: number; scan: number; met: boolean };
  rows: {
    row: string;
    label: string;
    note: string;
    reported_only: boolean;
    cause: Interval;
    where: Interval;
    owner: Interval;
    usd: number | null;
  }[];
  held: { runs: number; of: number };
  fallbacks: { runs: number; of: number };
  sources: string[];
};

// D-092: a confidence number code computes, against the three levels; D-087's blind test
type Ci = { mean: number; low: number; high: number };
type V4Arm = {
  primary: Ci;
  ece: number;
  guard_met: boolean;
  under: { runs: number; of: number; rest_right: number; under_right: number };
  reliability: { p: number; right: number; runs: number }[];
};
export type V4 = {
  reading:
    | "The number beats the levels."
    | "The number ranks better but is not calibrated."
    | "The number ties the levels."
    | "The levels beat the number.";
  shown: boolean;
  cases: number;
  quiet_cases: number;
  guard: number;
  threshold: number;
  arms: { a: V4Arm; b: V4Arm };
  d087: { kept: boolean; gained: number; lost: number; paired: number };
  quiet: Record<string, Ci>;
  sources: string[];
};

export type Failure = {
  id: string;
  title: string;
  date?: string;
  what_broke?: string;
  how_found?: string;
  root_cause?: string;
  fix?: string;
  before_after?: string;
  taught?: string;
  labels?: Record<string, string>;
  updates?: { label: string; text: string }[];
  extras?: { label: string; text: string }[];
};

const page = replaysJson as Replays;
export const replays = page.replays;
export const chosen = page.chosen;
export const credits = page.credits;
export const scoreboard = scoreboardJson as Scoreboard;
export const failures = failuresJson as Failure[];

export const REPO_URL = "https://github.com/adikan2k/sherlog";
