// The live airline replay (D-082, D-084). Every number on this page comes from
// site/data/airline.json, written by scripts/export_airline_data.py from one saved run.
import type { Metadata } from "next";
import Link from "next/link";

import { AirlineReplay } from "@/components/airline/AirlineReplay";
import { ScrollHint } from "@/components/ScrollHint";
import { Section } from "@/components/Section";
import { airline, type Tally, type Verdict } from "@/lib/airline";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { count, usd } from "@/lib/format";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Historical airline replay · Sherlog" };

const COLUMNS: Verdict[] = ["right", "wrong", "not scored", "false alarm"];

function Row({ label, what, t, strong }: { label: string; what: string; t: Tally; strong?: boolean }) {
  return (
    <TableRow className={cn("border-border hover:bg-card", strong && "bg-card")}>
      <TableHead
        scope="row"
        className={cn(
          "sticky left-0 z-10 h-auto min-w-40 py-4 font-normal whitespace-normal sm:min-w-64",
          strong ? "bg-card" : "bg-background",
        )}
      >
        <span className={cn("block font-semibold text-foreground", strong && "text-primary")}>{label}</span>
        <span className="mt-1 block text-xs text-muted-foreground">{what}</span>
      </TableHead>
      {COLUMNS.map((c) => (
        <TableCell key={c} className="text-right font-mono text-lg tabular-nums">
          {t[c]}
        </TableCell>
      ))}
    </TableRow>
  );
}

export default function AirlinePage() {
  const { run, tally, tally_paid: paid, statistics } = airline;
  const actions = airline.days.flatMap((d) => d.actions);
  const investigations = actions.filter((a) => a.kind === "paid");
  const sent = investigations.filter((a) => a.status !== "waiting for approval").length;
  const statsWin = statistics !== null && statistics.tally.right > tally.right;
  const abstained = investigations.filter((a) => a.abstained && a.verdict === "wrong").length;
  return (
    <main className="flex flex-col">
      <AirlineReplay />

      <Section
        label="How it ran"
        title="One morning at a time"
        intro={
          <>
            Each simulated morning, one more day of real flights lands in a folder, with a load
            log line. Sherlog checks {airline.metrics.length} numbers against their normal range
            for that weekday. When one moves, it opens an incident. It pays for a model
            investigation only on an incident&apos;s first day or when the picture changes, and
            answers the other days with statistics alone. Every report stops at the approval
            step: nothing is sent without a person.
          </>
        }
      >
        <dl className="grid grid-cols-2 gap-x-8 gap-y-6 sm:grid-cols-3 lg:grid-cols-6">
          {[
            [count(run.days), "days replayed"],
            [count(run.investigations), "paid investigations"],
            [usd(run.usd), "spent on the model, in all"],
            [run.per_paid_usd === null ? "n/a" : usd(run.per_paid_usd), "average cost of one paid investigation"],
            [run.per_paid_seconds === null ? "n/a" : `${Math.round(run.per_paid_seconds)} s`, "average time of one"],
            [count(sent), "reports sent without approval"],
          ].map(([v, what], i) => (
            <div key={i} className="flex flex-col">
              <dt className="mt-1 text-sm text-muted-foreground">{what}</dt>
              <dd className="order-first font-display text-4xl font-bold [font-stretch:75%]">{v}</dd>
            </div>
          ))}
        </dl>
      </Section>

      <Section
        label="The score"
        title="How often it was right"
        intro={
          <>
            Every alert was scored against answers written down before the full run, from the
            data alone: which days a storm explains, which days one airline explains, and the
            planted data bug. The same days were also run once with the model switched off.
            {statsWin && (
              <>
                {" "}
                <b className="font-semibold text-foreground">
                  On these days the model did not beat the statistics alone
                </b>
                : with the model off, {statistics.tally.right} answers were right; with it on,{" "}
                {tally.right}.
                {abstained > 0 && (
                  <>
                    {" "}
                    In {abstained} of its {paid.wrong} wrong answers it named no cause at
                    all.
                  </>
                )}{" "}
                Why is written up in{" "}
                <Link href="/failures" className="text-primary hover:underline">
                  what it gets wrong
                </Link>
                .
              </>
            )}
          </>
        }
      >
        <Table className="text-sm">
          <TableHeader>
            <TableRow className="border-border hover:bg-transparent">
              <TableHead className="sticky left-0 z-10 bg-background text-dim">Answers</TableHead>
              {COLUMNS.map((c) => (
                <TableHead key={c} className="text-right text-dim capitalize">
                  {c}
                </TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
              <Row label="Paid investigations" what="the model's answers, this run" t={paid} strong />
              <Row label="Every answer, this run" what="paid investigations and statistics-only days" t={tally} />
              {statistics && (
                <Row
                  label="The model switched off"
                  what="the same days, run again with statistics only"
                  t={statistics.tally}
                />
              )}
          </TableBody>
        </Table>
        <ScrollHint />
      </Section>

      <Section label="What is real" title="Real flights, simulated company">
        <ul className="flex max-w-3xl flex-col gap-3 text-base leading-relaxed text-muted-foreground">
          <li>
            Real: the flights and their dates (U.S. Department of Transportation, Bureau of
            Transportation Statistics, Reporting Carrier On-Time Performance; a US government
            work), the storm&apos;s dates and the public notes, each seen only from the day it was
            published, and the load log, written as each day landed.
          </li>
          <li>
            Planted on purpose: the double load on {run.faults.double_days.join(", ")}. Its log
            line says so.
          </li>
          <li>
            Simulated: the owners file, the desks reports are routed to, and the change log.
          </li>
          <li>
            Causes tied to real events are &ldquo;consistent with&rdquo;, not proven. Every number
            on this page comes from one saved run, replayed as it was recorded.
          </li>
        </ul>
      </Section>
    </main>
  );
}
