// How it works (D-078): the README's three stages, what is code and what is the model, the
// guardrails, and the MCP path. Stage numbers are list positions, not typed figures.
import type { Metadata } from "next";

import { PageHeader, Section } from "@/components/Section";
import { REPO_URL } from "@/lib/data";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "How it works · Sherlog" };

const STAGES = [
  {
    by: "code",
    title: "Is it real, and is the number right?",
    steps: [
      ["Did it move?", "a noise band learned from earlier weeks, with known events left out"],
      ["Is the number right?", "the change log, data checks, and the dashboard against the metric's definition"],
      ["Where did it move?", "a scan of every segment, with tests calibrated on clean weeks"],
    ],
  },
  {
    by: "model",
    title: "What could it be?",
    steps: [
      ["Propose causes", "the model reads the change log and the documents"],
      ["Test them", "with read-only tools that code runs, and fenced SQL"],
    ],
  },
  {
    by: "code",
    title: "Decide and route",
    steps: [
      ["Decide", "put each suspect back and check the timing; every query the surviving cause cites is re-run"],
      ["Name the kind of cause", "the model proposes it; code checks it against the facts and overrides it when they disagree"],
      ["Who acts?", "looked up in the owners file, never guessed"],
    ],
  },
] as const;

const GUARDRAILS = [
  ["Numbers come from code", "The model never produces a figure that reaches the report. It writes words around placeholders; code fills in every number."],
  ["Every supporting claim is re-run", "Before a report is written, an adjudicator executes again each query the surviving cause cites, and checks the result matches."],
  ["Code decides what is proven", "The model can propose causes and rule them out, but only a passing test can mark a cause as supported: put the segment back, and the metric should return to normal, starting when the data says the change did."],
  ["Owners are looked up, never guessed", "A catalog file says who owns each metric, table, pipeline and dashboard."],
  ["Read-only, fenced SQL", "The database is opened read-only, and every generated query must parse as a single SELECT on allowed tables, with a row limit and a timeout."],
  ["Untrusted text stays data", "Alert text, change-log entries and retrieved documents are never treated as instructions."],
  ["A person approves", "Nothing is sent until a person approves the report."],
] as const;

const TOOLS = [
  ["list_metrics", "the datasets and metrics it can investigate"],
  ["investigate_alert", "runs an investigation up to the approval pause and saves a draft; it never sends anything"],
  ["get_report", "reads a saved draft back"],
] as const;

export default function ArchitecturePage() {
  return (
    <main className="flex flex-col">
      <PageHeader label="How it works" title="Code decides. The model plans and explains.">
        Most analytics agents ask a model to read the data and write an answer. Sherlog uses
        the model where judgement helps, proposing and testing causes, and code for everything
        that must be right.
      </PageHeader>

      <Section label="An investigation" title="Three stages, then a person">
        <ol className="grid gap-4 lg:grid-cols-3">
          {STAGES.map((s, i) => (
            <li
              key={s.title}
              className={cn(
                "flex flex-col gap-5 rounded-lg border p-6",
                s.by === "model" ? "border-primary/50 bg-primary/5" : "border-border bg-card",
              )}
            >
              <p
                className={cn(
                  "font-mono text-xs tracking-wider uppercase",
                  s.by === "model" ? "text-primary" : "text-dim",
                )}
              >
                Stage {i + 1} · {s.by === "model" ? "the model, with code's tools" : "code"}
              </p>
              <h3 className="font-display text-3xl leading-tight font-bold text-balance [font-stretch:80%]">
                {s.title}
              </h3>
              <ul className="flex flex-col gap-3 text-sm leading-relaxed">
                {s.steps.map(([name, what]) => (
                  <li key={name}>
                    <span className="font-semibold text-foreground">{name}</span>{" "}
                    <span className="text-muted-foreground">{what}</span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
        <p className="mt-6 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          Then a person approves, and the report goes to the owning team. The model works in
          the amber stage, proposes the kind of cause (which code checks), and writes the
          report&apos;s words around the numbers code fills in; every other step is code. The
          model may also answer &ldquo;I don&apos;t know.&rdquo;
        </p>
      </Section>

      <Section label="Guardrails" title="What keeps the answer honest">
        <dl className="grid gap-x-12 gap-y-8 md:grid-cols-2 xl:grid-cols-3">
          {GUARDRAILS.map(([name, what]) => (
            <div key={name} className="flex flex-col gap-2 border-t border-border pt-5">
              <dt className="font-display text-2xl font-bold [font-stretch:80%]">{name}</dt>
              <dd className="text-sm leading-relaxed text-muted-foreground">{what}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section
        label="From Claude or Cursor"
        title="The same investigation, over MCP"
        intro={
          <>
            Sherlog also runs as an MCP server, so an assistant can start an investigation and
            read the draft. It runs the same graph to the approval pause and stops there: a
            person still approves.
          </>
        }
      >
        <dl className="grid gap-4 md:grid-cols-3">
          {TOOLS.map(([name, what]) => (
            <div key={name} className="flex flex-col gap-2 rounded-lg border border-border bg-card p-5">
              <dt className="font-mono text-sm text-primary">{name}</dt>
              <dd className="text-sm leading-relaxed text-muted-foreground">{what}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-6 text-sm text-muted-foreground">
          Setup is in the{" "}
          <a href={`${REPO_URL}#readme`} className="text-primary hover:underline">
            README
          </a>
          .
        </p>
      </Section>
    </main>
  );
}
