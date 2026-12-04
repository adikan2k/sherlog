// What Sherlog did about one metric on one day: a paid investigation or statistics only,
// its answer, where it was routed, and how it scored against the answers written before
// the run (D-082, D-084). All text and numbers come from site/data/airline.json.
import { type Action, metricLabel } from "@/lib/airline";
import type { Agreement } from "@/lib/data";
import { capital, secs, usd } from "@/lib/format";
import { cn } from "@/lib/utils";

const SCORE: Record<string, string> = {
  right: "Right",
  wrong: "Wrong",
  "not scored": "Not scored",
  "false alarm": "False alarm",
};

// D-089: Sherlog's answer against the statistics-only answer for the same day and metric
const AGREEMENT: Record<Agreement, string> = {
  agrees: "Sherlog agrees with the statistics alone",
  overrules: "Sherlog overrules the statistics alone",
  "no answer": "Sherlog declined to name a cause",
};

function Tag({ children, strong }: { children: React.ReactNode; strong?: boolean }) {
  return (
    <span
      className={cn(
        "rounded-sm border px-1.5 py-0.5 font-mono text-[10px] tracking-wider uppercase",
        strong ? "border-primary/60 text-primary" : "border-border text-dim",
      )}
    >
      {children}
    </span>
  );
}

export function ActionCard({ a }: { a: Action }) {
  const paid = a.kind === "paid";
  const named = a.pairs.length ? ` · ${a.pairs.join(", ")}` : "";
  const s = a.statistics;
  return (
    <article className="flex flex-col gap-5 rounded-lg border border-border bg-card p-6">
      <div className="flex flex-wrap gap-2">
        <Tag strong={paid}>{paid ? "Paid investigation" : "Statistics only"}</Tag>
        <Tag>
          {metricLabel(a.metric)} · incident {a.incident}
        </Tag>
      </div>
      {s && (
        <div className="rounded-md border border-border px-4 py-3">
          <p className="font-mono text-[11px] tracking-wider text-dim uppercase">
            Statistics alone · {secs(s.seconds)} · no model
          </p>
          <p className="mt-1 text-sm">
            {capital(s.cause)}
            {s.owner && (
              <span className="text-muted-foreground">
                {" "}
                → {s.owner} <span className="text-dim">(simulated owners file)</span>
              </span>
            )}
            {s.verdict && <span className="text-dim"> · {SCORE[s.verdict]}</span>}
          </p>
        </div>
      )}

      <div>
        <p className="text-sm text-muted-foreground">Why: {a.reason}</p>
        <h3
          className={cn(
            "mt-2 font-display text-3xl leading-tight font-bold [font-stretch:75%]",
            a.abstained ? "text-muted-foreground" : paid && "text-primary",
          )}
        >
          {a.abstained ? "No answer: it abstained" : `${capital(a.cause)}${named}`}
        </h3>
        {a.agreement && (
          <p
            className={cn(
              "mt-2 text-sm",
              a.agreement.kind === "overrules" ? "font-semibold text-primary" : "text-muted-foreground",
            )}
          >
            {AGREEMENT[a.agreement.kind]}
          </p>
        )}
      </div>

      {a.what_changed && (
        <div className="rounded-md border border-primary/40 bg-primary/5 px-4 py-3">
          <p className="font-mono text-[11px] tracking-wider text-primary uppercase">
            What changed since the last report · written by code
          </p>
          <pre className="mt-2 font-mono text-xs leading-relaxed whitespace-pre-wrap text-foreground">
            {a.what_changed}
          </pre>
        </div>
      )}

      {a.draft && (
        <details className="group">
          <summary className="cursor-pointer text-sm text-muted-foreground hover:text-foreground">
            Read the draft report
          </summary>
          <p className="mt-3 border-l-2 border-border pl-4 text-sm leading-relaxed text-muted-foreground">
            {a.draft}
          </p>
        </details>
      )}

      <p className="font-mono text-xs text-dim">
        {paid
          ? `${a.tool_calls} tool calls · cited queries re-run: ${
              a.validity === null ? "n/a" : `${Math.round(a.validity * 100)}%`
            } · ${usd(a.usd)} · ${Math.round(a.seconds)} s`
          : "No model call and no report: the statistics' own answer"}
      </p>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-border px-4 py-3 text-sm">
        <span>
          {a.owner ? (
            <>
              Routed to <b className="font-semibold">{a.owner}</b>{" "}
              <span className="text-dim">(simulated owners file)</span>
            </>
          ) : (
            <span className="text-dim">No owner named</span>
          )}
        </span>
        {paid && (
          <span className="font-mono text-xs tracking-wider text-primary uppercase">
            {a.status} · nothing sent
          </span>
        )}
      </div>

      {a.verdict && (
        <div className="border-t border-border pt-4 text-sm">
          <p>
            <span
              className={cn(
                "font-semibold",
                a.verdict === "right" ? "text-primary" : a.verdict === "not scored" ? "text-dim" : "text-foreground",
              )}
            >
              {SCORE[a.verdict]}.
            </span>{" "}
            <span className="text-muted-foreground">
              {a.expected
                ? `Expected, written down before the run: ${a.expected}.`
                : a.verdict === "false alarm"
                  ? "No alert was expected on this day."
                  : "The answers written before the run left this day open."}
            </span>
          </p>
        </div>
      )}
    </article>
  );
}
