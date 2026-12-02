import { TypedLog } from "@/components/TypedLog";
import type { Replay } from "@/lib/data";
import { duration } from "@/lib/format";
import { cn } from "@/lib/utils";

export function InvestigationLog({ r }: { r: Replay }) {
  const c = r.counts;
  return (
    <div className="flex flex-col gap-4">
      <p className="font-mono text-xs text-dim">
        {c.tool_calls} tool calls · {c.loop_steps} loop steps · {c.checks_passed} of {c.checks}{" "}
        data checks passed
      </p>
      <TypedLog className="flex flex-col gap-1.5 rounded-lg border border-border bg-card p-4 font-mono text-[13px] leading-relaxed sm:p-5">
        {r.log.map((l, i) => (
          <li
            key={i}
            data-pending=""
            className={cn(
              "grid grid-cols-[4.5rem_minmax(0,1fr)] gap-3",
              l.kind === "stage" && "text-foreground",
              l.kind === "call" && "text-muted-foreground",
              l.kind === "note" && "text-foreground italic",
            )}
          >
            <span className="text-right text-dim tabular-nums">
              {l.ms === null ? "" : duration(l.ms)}
            </span>
            <span className={cn("break-words", l.kind !== "stage" && "pl-4")}>
              {l.kind === "call" ? "↳ " : ""}
              {l.text}
            </span>
          </li>
        ))}
      </TypedLog>
      <p className="text-sm leading-relaxed text-muted-foreground">
        Each line is written by code from the run&apos;s saved record (
        <code className="font-mono text-xs">{r.source.run_file}</code>) and its trace (
        <code className="font-mono text-xs">{r.source.trace_file}</code>, both in
        Sherlog&apos;s data folder, not the repository), with each stage&apos;s recorded
        duration.
      </p>
    </div>
  );
}
