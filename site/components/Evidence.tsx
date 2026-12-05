import type { SuspectEvidence } from "@/lib/data";
import { cell, count, pct } from "@/lib/format";

// The saved put-it-back test behind a theory's reason (D-094): each query as it ran, the
// rows it returned, and what code made of them. A native <details>: it opens at once and
// nothing animates.
export function Evidence({ e }: { e: SuspectEvidence }) {
  const r = e.result;
  return (
    <details className="text-sm leading-relaxed text-muted-foreground">
      <summary className="cursor-pointer font-mono text-xs tracking-wider text-primary uppercase marker:text-dim hover:underline">
        See the queries and their rows
      </summary>
      <div className="mt-4 flex flex-col gap-5">
        <p>
          Code&apos;s test: {e.label}. Each query is shown as it ran, with the rows it returned.{" "}
          <code className="font-mono text-xs">num</code> is the metric&apos;s numerator and{" "}
          <code className="font-mono text-xs">den</code> its denominator, empty when the metric
          is a plain sum.
        </p>
        {e.queries.map((q, i) => (
          <div key={i} className="flex flex-col gap-2">
            <pre className="rounded-lg border border-border bg-card p-3 font-mono text-xs leading-relaxed break-words whitespace-pre-wrap [font-variant-ligatures:none]">
              {q.sql}
            </pre>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse font-mono text-xs tabular-nums">
                <thead>
                  <tr className="border-b border-border text-left text-dim">
                    {q.columns.map((c) => (
                      <th key={c} scope="col" className="py-1 pr-4 font-normal last:pr-0">
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {q.rows.map((row, j) => (
                    <tr key={j} className="border-b border-border/50">
                      {row.map((v, k) => (
                        <td key={k} className="py-1 pr-4 last:pr-0">
                          {cell(v)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {q.more > 0 && <p className="text-xs">and {count(q.more)} more rows, not shown</p>}
          </div>
        ))}
        <p>
          From these rows, code (<code className="font-mono text-xs">{e.function}</code>)
          worked out: this period, {cell(r.observed)}; with the segment put back at its usual
          level, {cell(r.restored)}; the usual total, {cell(r.baseline)}.
          {r.restored_change !== null && (
            <> Put back, the total stands at {pct(r.restored_change)} against usual.</>
          )}
        </p>
      </div>
    </details>
  );
}
