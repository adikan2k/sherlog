// The site's only data: the three files scripts/export_site_data.py writes (D-078).
// Pages read numbers from here and never type them.
import failuresJson from "@/data/failures.json";
import replayJson from "@/data/replay.json";
import scoreboardJson from "@/data/scoreboard.json";

export type Interval = { mean: number; low: number; high: number; n?: number } | null;

export type LogLine = { kind: "stage" | "call" | "note"; text: string; ms: number | null };

export type Suspect = {
  id: string;
  title: string;
  by: "code" | "agent";
  kind: "check" | "hypothesis";
  state: "struck" | "open" | "supported";
  reason: string;
};

export type Replay = {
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
  value: number;
  baseline: number;
  baseline_weeks: number;
  series: { week: string; value: number | null }[];
  series_weeks: { before: number; after: number };
  event: { name: string; start: string; source: string };
  log: LogLine[];
  suspects: Suspect[];
  verdict: {
    cause_type: string;
    number_wrong: boolean;
    label: string;
    text: string;
    owners: string[];
    routing_reason: string;
    confidence: string;
  };
  message: string;
  counts: { checks: number; checks_passed: number; tool_calls: number; loop_steps: number };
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

export const replay = replayJson as Replay;
export const scoreboard = scoreboardJson as Scoreboard;
export const failures = failuresJson as Failure[];

export const REPO_URL = "https://github.com/adikan2k/sherlog";
