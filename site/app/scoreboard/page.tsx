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
import { diff, score, scoreName, share, standing, usd } from "@/lib/format";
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
  const v2 = s.v2;
  const agent2 = v2.rows.find((r) => r.row === "agent")!;
  const prompt2 = v2.rows.find((r) => r.row === "b0")!;
  const rules2 = v2.rows.find((r) => r.row === "b1plus")!;
  const plain = v2.rows.find((r) => r.row === "free_sql")!;
  const fs = v2.free_sql;
  const v3 = s.v3;
  const v4 = s.v4;
  const scan3 = v3.rows.find((r) => r.row === "b1plus_scan")!;
  const pick3 = v3.rows.find((r) => r.row === "b1plus_pick")!;
  const hand3 = v3.rows.find((r) => r.row === "b1plus")!;
  const verdict3 = {
    "pick beats scan": "the model's pick wins.",
    "pick ties scan": "a tie: the model's pick does no better.",
    "scan beats pick": "a loss for the model's pick, published first.",
  }[v3.reading];
  const verdict = {
    "structure wins": "Sherlog's structure wins on answers.",
    "as well": "it answers as well as Sherlog.",
    loss: "a loss for Sherlog, published first.",
    mixed: "a mixed result, reported score by score.",
  }[fs.reading];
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
        {met ? "That clears the bar." : "That is a tie: the target was missed, and is published unchanged."}{" "}
        On a second sealed set built for the one job only a model can do, reading a messy note,
        Sherlog led rules only on owner by {diff(v2.owner_diff.mean)}; counted the stricter way, by{" "}
        {diff(v2.by_top_segment.mean)}. A plain SQL agent given the same notes then found where the
        change happened {score(plain.where!.mean)} of the time against Sherlog&apos;s{" "}
        {score(agent2.where!.mean)}: {verdict} But it named a wrong cause on the decoy and quiet
        cases {score(fs.named_wrong.free_sql!)} of the time, against Sherlog&apos;s{" "}
        {score(fs.named_wrong.agent!)}. On a third sealed set, letting the model choose which columns
        to break a number down by found where the change happened {score(pick3.where!.mean)} of the
        time; code scanning every usable column, {score(scan3.where!.mean)}: {verdict3}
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
        label="The fair test"
        title="Where a model should win"
        intro={
          <>
            The held-out cases barely let the model compete. These {v2.cases} sealed cases do: the
            numbers point two ways, and only a messily written note settles the answer (Portuguese
            names, typos, chat around it, and decoy notes about segments that did not move). The bar,
            set before the cases existed: beat rules only on owner by {diff(v2.target.value)}.
          </>
        }
      >
        <p className="mb-6 max-w-3xl text-sm leading-relaxed text-foreground">
          First, the plain SQL agent: a model with read-only SQL, the same notes and documents, and
          none of Sherlog&apos;s structure. Against Sherlog, on where it {standing(fs.vs_agent.where)}{" "}
          ({diff(fs.vs_agent.where.mean)}, interval {diff(fs.vs_agent.where.low)} to{" "}
          {diff(fs.vs_agent.where.high)}); on owner it {standing(fs.vs_agent.owner)} (
          {diff(fs.vs_agent.owner.mean)}, interval {diff(fs.vs_agent.owner.low)} to{" "}
          {diff(fs.vs_agent.owner.high)}). By the rule written
          before its run, that is {verdict} It does it by following the note: on the decoy and
          quiet cases, where the note is about a segment that did not move, it named a wrong cause{" "}
          {score(fs.named_wrong.free_sql!)} of
          the time, against Sherlog&apos;s {score(fs.named_wrong.agent!)} and rules only&apos;s{" "}
          {score(fs.named_wrong.b1plus!)}. None of its answers is proven by a test, and{" "}
          {share(fs.validity!, 0)} of the numbers it typed match what it was shown.
        </p>
        <p className="mb-6 max-w-3xl text-sm leading-relaxed text-foreground">
          Sherlog leads rules only on owner by {diff(v2.owner_diff.mean)} (interval{" "}
          {diff(v2.owner_diff.low)} to {diff(v2.owner_diff.high)}):{" "}
          {v2.met ? "the target is met as written." : "the target is missed."}{" "}
          But in some runs the report&apos;s top segment named a different team from the one the case
          went to (
          <a href={`/failures#${v2.flaw}`} className="text-primary hover:underline">
            {v2.flaw}
          </a>
          ). Counted by the top segment, the lead is {diff(v2.by_top_segment.mean)} (interval{" "}
          {diff(v2.by_top_segment.low)} to {diff(v2.by_top_segment.high)}),{" "}
          {v2.by_top_segment.mean >= v2.target.value && v2.by_top_segment.low > 0
            ? "which would also meet it."
            : "which would miss it. Both are published."}
        </p>
        <p className="mb-6 max-w-3xl text-sm leading-relaxed text-foreground">
          The guard was that Sherlog is wrong on the decoy and quiet cases no more often than rules
          only. As written it {v2.guard_met ? "held" : "failed"}: {score(agent2.misled!.mean)}{" "}
          against {score(rules2.misled!.mean)}, but that count includes rules only missing a drop
          altogether. Counting only answers that named a wrong cause, Sherlog was wrong{" "}
          {score(v2.named_wrong.agent!)} of the time against {score(v2.named_wrong.b1plus!)}
          {v2.named_wrong.agent! <= v2.named_wrong.b1plus!
            ? ", so it holds that way too."
            : ", so read that way the guard fails."}
        </p>
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Method</TableHead>
              <TableHead className="text-dim">Owner</TableHead>
              <TableHead className="text-dim">Where</TableHead>
              <TableHead className="text-dim">Wrong on decoy and quiet cases</TableHead>
              <TableHead className="text-dim">Proven right</TableHead>
              <TableHead className="text-dim">Right but unproven</TableHead>
              <TableHead className="text-right text-dim">Cost per investigation</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {v2.rows.map((r) => (
              <TableRow
                key={r.row}
                className={cn("border-border hover:bg-card", r.row === "agent" && "bg-card")}
              >
                <TableCell
                  className={cn(
                    "sticky left-0 z-10 min-w-36 py-4 font-semibold whitespace-normal",
                    r.row === "agent" ? "bg-card text-primary" : "bg-background",
                  )}
                >
                  {r.label}
                </TableCell>
                <TableCell>
                  <Interval v={r.owner} strong />
                </TableCell>
                <TableCell>
                  <Interval v={r.where} />
                </TableCell>
                <TableCell>
                  <Interval v={r.misled} />
                </TableCell>
                <TableCell>
                  <Interval v={r.earned} />
                </TableCell>
                <TableCell>
                  <Interval v={r.lucky} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {r.usd === null ? "n/a" : usd(r.usd)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>

        <Table className="mt-10 text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Owner right, by kind of case</TableHead>
              <TableHead className="text-dim">Cases</TableHead>
              {v2.rows.map((r) => (
                <TableHead key={r.row} className="text-dim">
                  {r.label}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {v2.families.map((f) => (
              <TableRow key={f.family} className="border-border hover:bg-card">
                <TableCell className="sticky left-0 z-10 bg-background py-4 font-semibold first-letter:uppercase">
                  {f.family}
                </TableCell>
                <TableCell className="tabular-nums">{f.cases}</TableCell>
                {v2.rows.map((r) => {
                  const x = f.owner[r.row];
                  return (
                    <TableCell key={r.row} className="tabular-nums">
                      {x === null || x === undefined ? "n/a" : score(x)}
                    </TableCell>
                  );
                })}
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>

        <ul className="mt-8 flex max-w-3xl list-disc flex-col gap-3 pl-5 text-sm leading-relaxed text-muted-foreground">
          <li>
            Where rules only did notice the change, Sherlog leads on owner by{" "}
            {diff(v2.split.noticed.mean)} (interval {diff(v2.split.noticed.low)} to{" "}
            {diff(v2.split.noticed.high)}, {v2.split.noticed.cases} cases). Counted by the
            report&apos;s top segment, by {diff(v2.split_top_segment.noticed.mean)} (interval{" "}
            {diff(v2.split_top_segment.noticed.low)} to {diff(v2.split_top_segment.noticed.high)}).{" "}
            {v2.split_top_segment.noticed.low > 0
              ? "Either way, the gain comes from reading the note."
              : "So reading the note shows in where the case is sent, not in the segment the report names first; the rest of the lead comes from drops the rules missed."}
          </li>
          <li>
            A single prompt scores {score(prompt2.owner!.mean)} on owner against Sherlog&apos;s{" "}
            {score(agent2.owner!.mean)}, but{" "}
            {prompt2.lucky && prompt2.lucky.mean === 1
              ? "none of its right answers is backed by a test: it cannot run one."
              : `${share(prompt2.lucky!.mean, 0)} of its right answers are unproven.`}{" "}
            Sherlog proved the right segment with its own put-it-back test on{" "}
            {share(agent2.earned!.mean, 0)} of the cases with a planted drop;{" "}
            {share(agent2.lucky!.mean, 0)} of its right top picks had no test behind them.
          </li>
        </ul>
        <p className="mt-8 font-mono text-xs leading-relaxed text-dim">
          Sources: {v2.sources.join(", ")}.
        </p>
      </Section>

      <Section
        label="Who picks the columns"
        title="The model's pick against code's scan"
        intro={
          <>
            A person used to write down which columns Sherlog may break a number down by. Some
            products let a model choose them instead, per alert. On {v3.cases} sealed cases, most
            with the change planted in a column nobody wrote down, code profiled the table and kept
            every usable column; the model then picked from that list before any scan. The bar, set
            before the cases existed: the pick beats scanning the whole list on where by{" "}
            {diff(v3.target.value)}, without losing ground on the hand-picked columns or raising more
            false alarms.
          </>
        }
      >
        <p className="mb-6 max-w-3xl text-sm leading-relaxed text-foreground">
          The result is {verdict3} It is a loss for one prompt, written before any case and not
          tuned afterwards. On where, the pick minus the whole list is{" "}
          {diff(v3.primary.mean)} (interval {diff(v3.primary.low)} to {diff(v3.primary.high)},{" "}
          {v3.primary.n} cases with a planted change). On the cases planted in a hand-picked
          column it {v3.hand_guard.met ? "held its ground" : "also did worse than the hand list"} (
          {diff(v3.hand_guard.mean)}, interval {diff(v3.hand_guard.low)} to{" "}
          {diff(v3.hand_guard.high)}). On quiet weeks both raised a false alarm{" "}
          {v3.quiet_guard.pick === v3.quiet_guard.scan
            ? `${share(v3.quiet_guard.pick, 0)} of the time.`
            : `${share(v3.quiet_guard.pick, 0)} and ${share(v3.quiet_guard.scan, 0)} of the time.`}{" "}
          The model kept the column the change was planted in on {v3.held.runs} of {v3.held.of}{" "}
          runs, and never fell back to the whole list. Scanning the whole list beat the hand list by
          finding changes in columns nobody wrote down: {score(scan3.where!.mean)} against{" "}
          {score(hand3.where!.mean)}.
        </p>
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Method</TableHead>
              <TableHead className="text-dim">Where</TableHead>
              <TableHead className="text-dim">Owner</TableHead>
              <TableHead className="text-dim">Kind of cause</TableHead>
              <TableHead className="text-right text-dim">Cost per investigation</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {v3.rows.map((r) => (
              <TableRow
                key={r.row}
                className={cn("border-border hover:bg-card", r.row === "b1plus_scan" && "bg-card")}
              >
                <TableCell
                  className={cn(
                    "sticky left-0 z-10 min-w-36 py-4 whitespace-normal sm:min-w-56",
                    r.row === "b1plus_scan" ? "bg-card" : "bg-background",
                  )}
                >
                  <p className={cn("font-semibold", r.row === "b1plus_scan" && "text-primary")}>
                    {r.label}
                    {r.reported_only && (
                      <span className="ml-2 rounded-sm border border-border px-1.5 py-0.5 font-mono text-[10px] font-normal tracking-wider text-dim uppercase">
                        reported only
                      </span>
                    )}
                  </p>
                  <p className="mt-1 text-xs text-muted-foreground">{r.note}</p>
                </TableCell>
                <TableCell>
                  <Interval v={r.where} strong />
                </TableCell>
                <TableCell>
                  <Interval v={r.owner} />
                </TableCell>
                <TableCell>
                  <Interval v={r.cause} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {r.usd === null ? "n/a" : usd(r.usd)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 font-mono text-xs text-dim sm:hidden">Scroll sideways for every column</p>
        <p className="mt-8 font-mono text-xs leading-relaxed text-dim">
          Sources: {v3.sources.join(", ")}. The owners of the new columns are simulated.
        </p>
      </Section>

      <Section
        label="How sure is it"
        title="A confidence number, kept off by its own rule"
        intro={
          <>
            Code already decides how sure Sherlog is: high, medium or low, never the model&apos;s
            word. On {v4.cases} new sealed cases we tested a number instead: the chance the answer
            is right, worked out by code from six of its own checks, fitted once on open cases and
            frozen. The bar, set before the cases existed: predict right answers better than the
            three levels, and be off by no more than {score(v4.guard)} on average.
          </>
        }
      >
        <p className="mb-6 max-w-3xl text-sm leading-relaxed text-foreground">
          {v4.shown ? "The number is shown in the report." : "The number is not shown."} It beat the
          levels on the agent it was fitted for (Brier score {diff(v4.arms.a.primary.mean)}, interval{" "}
          {diff(v4.arms.a.primary.low)} to {diff(v4.arms.a.primary.high)}; off by{" "}
          {score(v4.arms.a.ece)}), and every answer it put under {score(v4.threshold)} was wrong (
          {v4.arms.a.under.runs} of {v4.arms.a.under.of}). But a second change on the same cases,
          one choice for the report&apos;s top segment and its owner, passed its own blind test (
          {v4.d087.gained} runs better, {v4.d087.lost} worse), so that code ships, and the rule said
          the number must pass there too. There it is too cautious: off by {score(v4.arms.b.ece)},
          over the bar. It stays off until it is refitted and tested again. On {v4.quiet_cases} quiet
          weeks Sherlog raised a false alarm {share(v4.quiet.agent.mean, 0)} of the time; the rules,{" "}
          {share(v4.quiet.b1plus.mean, 0)}.
        </p>
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="text-dim">The number said</TableHead>
              <TableHead className="text-dim">Right, as fitted</TableHead>
              <TableHead className="text-dim">Right, code that ships</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {v4.arms.a.reliability.map((r, i) => (
              <TableRow key={r.p} className="border-border hover:bg-card">
                <TableCell className="tabular-nums">{share(r.p, 0)}</TableCell>
                <TableCell className="tabular-nums">{share(r.right, 0)}</TableCell>
                <TableCell className="tabular-nums">
                  {share(v4.arms.b.reliability[i].right, 0)} (said{" "}
                  {share(v4.arms.b.reliability[i].p, 0)})
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-8 font-mono text-xs leading-relaxed text-dim">
          Each row is a fifth of the answers, sorted by the number. Sources:{" "}
          {v4.sources.join(", ")}.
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
