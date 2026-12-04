import { ApproveButton } from "@/components/ApproveButton";
import type { Replay } from "@/lib/data";
import { secs } from "@/lib/format";
import { cn } from "@/lib/utils";

const NUMBER: Record<Replay["verdict"]["number"], string> = {
  right: "No: it is right",
  wrong: "Yes: fix the data, not the business",
  redefined: "No, but it means something new",
};

export function Verdict({ r }: { r: Replay }) {
  const v = r.verdict;
  return (
    <div className="grid gap-10 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
      <div className="flex flex-col gap-5">
        <p className="font-display text-4xl leading-[1.05] font-bold text-balance [font-stretch:80%] sm:text-5xl">
          <span className="text-primary">{v.label}:</span> {v.text}.
        </p>
        <p className="text-base leading-relaxed text-muted-foreground">
          {r.seconds === null ? "Sherlog's report: " : `Sherlog's report, ${secs(r.seconds)} in all: `}
          <span
            className={cn(
              r.agreement.kind === "overrules" ? "font-semibold text-primary" : "text-foreground",
            )}
          >
            {r.agreement.text}
          </span>
          .
        </p>
        <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 text-sm">
          <dt className="font-mono text-xs text-dim uppercase">Number wrong?</dt>
          <dd>{NUMBER[v.number]}</dd>
          <dt className="font-mono text-xs text-dim uppercase">Confidence</dt>
          <dd>{v.confidence}</dd>
        </dl>
        <p className="max-w-xl text-sm leading-relaxed text-muted-foreground">
          {r.event
            ? `The ${r.event.name} is a real event, so the cause is consistent with it, not proven. `
            : "The change was planted, so its true cause is known, and this verdict matches it. "}
          Every query the supported cause cites was re-run by code before this verdict was
          written.
        </p>
      </div>
      <div className="flex flex-col gap-5 rounded-lg border border-border bg-card p-5 sm:p-6">
        <p className="font-mono text-xs text-dim uppercase">Routed to</p>
        <p className="font-mono text-lg text-foreground">{v.owners.join(", ")}</p>
        <p className="text-sm leading-relaxed text-muted-foreground">{v.routing_reason}.</p>
        <p className="text-xs leading-relaxed text-dim">
          The owner is a lookup in the owners file, never a model guess. The owners file, like
          the change log and pipeline log, is simulated for this project.
        </p>
        <ApproveButton message={r.message} />
      </div>
    </div>
  );
}
