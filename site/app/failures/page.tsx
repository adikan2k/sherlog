// What it gets wrong (D-078): the failure log as written, newest first, from
// site/data/failures.json (docs/FAILURES.md).
import type { Metadata } from "next";

import { Inline, Prose } from "@/components/Prose";
import { PageHeader } from "@/components/Section";
import { failures, type Failure } from "@/lib/data";

export const metadata: Metadata = { title: "What it gets wrong · Sherlog" };

const FIELDS: { key: keyof Failure; label: string }[] = [
  { key: "what_broke", label: "What broke" },
  { key: "how_found", label: "How it was found" },
  { key: "root_cause", label: "Root cause" },
  { key: "fix", label: "Fix" },
  { key: "before_after", label: "Before / after" },
  { key: "taught", label: "What it taught me" },
];

function Card({ f }: { f: Failure }) {
  return (
    <article className="flex min-w-0 flex-col gap-5 rounded-lg border border-border bg-card p-6 [overflow-wrap:anywhere] sm:p-8">
      <header className="flex flex-col gap-2">
        <p className="font-mono text-xs tracking-wider text-dim uppercase">
          {f.id}
          {f.date && <span className="normal-case"> · {f.date}</span>}
        </p>
        <h2 className="font-display text-2xl leading-tight font-bold text-balance [font-stretch:80%] sm:text-3xl">
          {f.title}
        </h2>
      </header>
      <dl className="flex flex-col gap-4 text-sm leading-relaxed text-muted-foreground">
        {FIELDS.filter((x) => f[x.key]).map((x) => (
          <div key={x.key} className="flex flex-col gap-1.5">
            <dt className="font-mono text-[11px] tracking-wider text-dim">
              <span className="uppercase">{x.label}</span>
              {/* the rest of a qualified name as written, e.g. "tried" or the result files */}
              {f.labels?.[x.key] && (
                <span> <Inline text={f.labels[x.key].slice(x.label.length).trim()} /></span>
              )}
            </dt>
            <dd>
              <Prose text={f[x.key] as string} />
            </dd>
          </div>
        ))}
        {f.extras?.map((x, i) => (
          <div key={`extra-${i}`} className="flex flex-col gap-1.5">
            <dt className="font-mono text-[11px] tracking-wider text-dim">
              <Inline text={x.label} />
            </dt>
            <dd>
              <Prose text={x.text} />
            </dd>
          </div>
        ))}
        {f.updates?.map((u, i) => (
          <div key={`update-${i}`} className="flex flex-col gap-1.5 border-l-2 border-primary/60 pl-4">
            <dt className="font-mono text-[11px] tracking-wider text-primary">
              <Inline text={u.label} />
            </dt>
            <dd>
              <Prose text={u.text} />
            </dd>
          </div>
        ))}
      </dl>
    </article>
  );
}

export default function FailuresPage() {
  return (
    <main className="flex flex-col">
      <PageHeader label="What it gets wrong" title="The failure log">
        Every real failure, as written while building: what broke, how it was found, the fix,
        and the numbers before and after. {failures.length} entries, newest first.
      </PageHeader>
      <div className="page-width grid gap-6 py-10 lg:grid-cols-2">
        {failures.map((f) => (
          <Card key={f.id} f={f} />
        ))}
      </div>
    </main>
  );
}
