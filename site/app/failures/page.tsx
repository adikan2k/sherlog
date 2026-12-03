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
    <article
      id={f.id}
      className="flex min-w-0 scroll-mt-8 flex-col gap-5 rounded-lg border border-border bg-card p-6 [overflow-wrap:anywhere] sm:p-8"
    >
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

// The three lessons the log adds up to (D-085), each linked to the entries behind it.
const LESSONS: { title: string; text: string; ids: string[] }[] = [
  {
    title: "Rules and statistics did most of the work",
    text: "On the sealed cases and on the second dataset the model did not beat Sherlog's own rules. What it adds is the written report whose every number re-runs, not accuracy.",
    ids: ["F-023", "F-024"],
  },
  {
    title: "A model can mistake “explained” for “ruled out”",
    text: "On the airline replay it dropped the right answer because a news note explained it. Code, not the model, has to decide what is proven.",
    ids: ["F-027", "F-012"],
  },
  {
    title: "Check the test before trusting the score",
    text: "Some early cases could not be passed by any method, and the sealed cases had to share weeks with the tuning cases. Who chose the exam has to be asked of every case.",
    ids: ["F-003", "F-022"],
  },
];

export default function FailuresPage() {
  return (
    <main className="flex flex-col">
      <PageHeader label="What it gets wrong" title="The failure log">
        Every real failure, as written while building: what broke, how it was found, the fix,
        and the numbers before and after. {failures.length} entries, newest first.
      </PageHeader>
      <section className="page-width py-6" aria-labelledby="lessons">
        <h2 id="lessons" className="font-mono text-xs tracking-[0.2em] text-dim uppercase">
          What it adds up to
        </h2>
        <ol className="mt-5 grid gap-6 lg:grid-cols-3">
          {LESSONS.filter((l) => l.ids.every((id) => failures.some((f) => f.id === id))).map((l) => (
            <li key={l.title} className="flex flex-col gap-3 rounded-lg border border-primary/40 bg-card p-6">
              <p className="font-display text-2xl leading-tight font-bold text-balance [font-stretch:80%]">
                {l.title}
              </p>
              <p className="text-sm leading-relaxed text-muted-foreground">{l.text}</p>
              <p className="font-mono text-xs text-dim">
                See{" "}
                {l.ids.map((id, i) => (
                  <span key={id}>
                    {i > 0 && ", "}
                    <a href={`#${id}`} className="text-primary hover:underline">
                      {id}
                    </a>
                  </span>
                ))}
              </p>
            </li>
          ))}
        </ol>
        <p className="mt-6 max-w-3xl text-sm text-muted-foreground">
          The entries below are the log as it was written while building, in its own shorthand:
          the method names are the reports&apos; short codes, and decisions are numbered as in the
          repository.
        </p>
      </section>
      <div className="page-width grid gap-6 py-10 lg:grid-cols-2">
        {failures.map((f) => (
          <Card key={f.id} f={f} />
        ))}
      </div>
    </main>
  );
}
