// What the rules alone said about this alert, before Sherlog's investigation (D-089). Static:
// present from the start, nothing moves. The answer is computed at export by the same code as
// the scoreboard's "Rules only" row; its time comes from this run's own trace.
import type { Replay } from "@/lib/data";
import { secs } from "@/lib/format";

export function RulesCard({ r }: { r: Replay }) {
  const rules = r.rules;
  return (
    <div className="mb-10 flex flex-col gap-3 rounded-lg border border-border bg-card p-5 sm:p-6">
      <p className="font-mono text-xs text-dim uppercase">
        {rules.seconds === null ? "The rules" : `The rules, in ${secs(rules.seconds)}`}
      </p>
      <p className="font-display text-2xl leading-tight font-bold [font-stretch:80%]">
        {rules.label}
        {rules.segment && <span className="text-muted-foreground"> · {rules.segment}</span>}
      </p>
      <p className="font-mono text-sm text-muted-foreground">
        {rules.owner ? `→ ${rules.owner}` : "No owner named"}
        {rules.owner && <span className="font-sans text-xs text-dim"> (simulated owners file)</span>}
      </p>
      <p className="max-w-3xl text-sm leading-relaxed text-muted-foreground">
        Sherlog&apos;s statistics and rules alone, no model: the same code as the scoreboard&apos;s
        Rules only row. Sherlog&apos;s investigation starts from this answer.
      </p>
    </div>
  );
}
