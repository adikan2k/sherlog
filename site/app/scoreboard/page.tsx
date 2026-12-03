// The full scoreboard (D-078), every value from site/data/scoreboard.json.
import type { Metadata } from "next";

import { Interval } from "@/components/Interval";
import { PageHeader, Section } from "@/components/Section";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { scoreboard as s } from "@/lib/data";
import { diff, scoreName, share, usd } from "@/lib/format";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Scoreboard · Sherlog" };

export default function ScoreboardPage() {
  const agent = s.rows.find((r) => r.row === "agent")!;
  const rules = s.rows.find((r) => r.row === "b1plus")!;
  const lead = s.paired.find((p) => p.against === "b1plus" && p.score === "cause type")!;
  const prompt = s.rows.find((r) => r.row === "b0")!;
  const met = lead.mean >= s.target.value;
  const against = Array.from(new Set(s.paired.map((p) => p.against)));
  const scores = Array.from(new Set(s.paired.map((p) => p.score)));
  return (
    <main className="flex flex-col">
      <PageHeader label="The scoreboard" title="What the tests show">
        On {s.cases.heldout} sealed cases: rules alone name the right kind of cause{" "}
        {share(rules.cause!.mean, 0)} of the time, for nothing. A single prompt manages{" "}
        {share(prompt.cause!.mean, 0)}; Sherlog, {share(agent.cause!.mean, 0)}, and{" "}
        {agent.validity!.mean === 1
          ? "every number it cited re-ran to the same value"
          : `${share(agent.validity!.mean, 0)} of the numbers it cited re-ran to the same value`}
        . Before the run the bar was set: beat {rules.label.toLowerCase()} by{" "}
        {diff(s.target.value)}. Sherlog leads by {diff(lead.mean)} (interval {diff(lead.low)} to{" "}
        {diff(lead.high)}).{" "}
        {met ? "That clears the bar." : "That is a tie: the target was missed, and is published unchanged."}
      </PageHeader>

      <Section
        label="Held-out cases"
        title="Every method, scored on the same cases"
        intro={
          <>
            Each cell is the share of cases it got right, with its confidence interval. The cases were
            built and sealed before any method saw them, and run once.
          </>
        }
      >
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Method</TableHead>
              <TableHead className="text-dim">Kind of cause</TableHead>
              <TableHead className="text-dim">Where</TableHead>
              <TableHead className="text-dim">Owner</TableHead>
              <TableHead className="text-dim">Is the number wrong?</TableHead>
              <TableHead className="text-dim">Cited queries re-run</TableHead>
              <TableHead className="text-right text-dim">Cost per investigation</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {s.rows.map((r) => (
              <TableRow
                key={r.row}
                className={cn("border-border hover:bg-card", r.row === "agent" && "bg-card")}
              >
                <TableCell className={cn("sticky left-0 z-10 min-w-36 py-4 whitespace-normal sm:min-w-56", r.row === "agent" ? "bg-card" : "bg-background")}>
                  <p className={cn("font-semibold", r.row === "agent" && "text-primary")}>
                    {r.label}
                    {!r.blind && (
                      <span className="ml-2 rounded-sm border border-border px-1.5 py-0.5 font-mono text-[10px] font-normal tracking-wider text-dim uppercase">
                        add-on, not blind
                      </span>
                    )}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">{r.what}</p>
                </TableCell>
                <TableCell>
                  <Interval v={r.cause} strong />
                </TableCell>
                <TableCell>
                  <Interval v={r.where} />
                </TableCell>
                <TableCell>
                  <Interval v={r.owner} />
                </TableCell>
                <TableCell>
                  <Interval v={r.triage} />
                </TableCell>
                <TableCell>
                  <Interval v={r.validity} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {r.usd === null ? "n/a" : usd(r.usd)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>
        <p className="mt-6 max-w-3xl text-sm leading-relaxed text-muted-foreground">
          The rules-first row was added after the held-out run was planned, so it is an add-on and
          not a blind result. Sherlog&apos;s median time per investigation was{" "}
          {s.latency.median_s} seconds (slowest twentieth: {s.latency.p95_s}), the first run
          measured without saved model replies.
        </p>
      </Section>

      <Section
        label="Paired differences"
        title={`${agent.label} against each method`}
        intro={
          <>
            The difference per case, averaged, with its confidence interval. A difference counts only
            when its interval leaves out zero.
          </>
        }
      >
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Against</TableHead>
              {scores.map((sc) => (
                <TableHead key={sc} className="text-dim">
                  {scoreName(sc)}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {against.map((a) => (
              <TableRow key={a} className="border-border hover:bg-card">
                <TableCell className="sticky left-0 z-10 bg-background py-4 font-semibold">
                  {s.paired.find((p) => p.against === a)!.against_label}
                </TableCell>
                {scores.map((sc) => {
                  const p = s.paired.find((x) => x.against === a && x.score === sc);
                  return (
                    <TableCell key={sc}>
                      {p ? (
                        <span className={cn(p.claimable ? "text-foreground" : "text-muted-foreground")}>
                          <Interval v={p} signed strong={p.claimable} />
                          <span className="ml-2 font-mono text-[10px] tracking-wider uppercase">
                            {p.claimable ? "real" : "tie"}
                          </span>
                        </span>
                      ) : (
                        <span className="text-dim">n/a</span>
                      )}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>
      </Section>

      <Section
        label="Error kinds"
        title="Which mistakes each method makes"
        intro={
          <>
            Triage asks the first question: is the number wrong, or did the business change? The
            other columns are the share of each kind of case that went wrong, out of the cases
            of that kind.
          </>
        }
      >
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Method</TableHead>
              <TableHead className="text-dim">Triage right</TableHead>
              <TableHead className="text-dim">False alarms</TableHead>
              <TableHead className="text-dim">Missed changes</TableHead>
              <TableHead className="text-dim">A data bug called business</TableHead>
              <TableHead className="text-dim">Business called a data bug</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {s.kinds.map((k) => (
              <TableRow key={k.row} className="border-border hover:bg-card">
                <TableCell className="sticky left-0 z-10 bg-background py-4 font-semibold">{k.label}</TableCell>
                <TableCell>
                  <Interval v={k.triage} strong />
                </TableCell>
                <TableCell>
                  <Interval v={k.false_alarms} />
                </TableCell>
                <TableCell>
                  <Interval v={k.missed_changes} />
                </TableCell>
                <TableCell>
                  <Interval v={k.bug_as_business} />
                </TableCell>
                <TableCell>
                  <Interval v={k.business_as_bug} />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>
      </Section>

      <Section
        label="A second dataset"
        title="The same agent on a UK retailer"
        intro={
          <>
            {s.cases.transfer} sealed cases on UCI Online Retail, set up by configuration alone:
            no agent code changed. Every method that stands on Sherlog&apos;s statistics lost ground; the model
            did not make up for it.
          </>
        }
      >
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Method</TableHead>
              <TableHead className="text-dim">Kind of cause, Olist held-out</TableHead>
              <TableHead className="text-dim">Kind of cause, second dataset</TableHead>
              <TableHead className="text-right text-dim">Change</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {s.transfer.map((t) => (
              <TableRow key={t.row} className="border-border hover:bg-card">
                <TableCell className="sticky left-0 z-10 bg-background py-4 font-semibold">{t.label}</TableCell>
                <TableCell>
                  <Interval v={t.olist} />
                </TableCell>
                <TableCell>
                  <Interval v={t.transfer} strong />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {t.olist && t.transfer ? diff(t.transfer.mean - t.olist.mean) : "n/a"}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>
        <p className="mt-8 font-mono text-xs leading-relaxed text-dim">
          Sources: {s.sources.join(", ")}. Every result is in docs/EVAL_REPORT.md.
        </p>
      </Section>
    </main>
  );
}
