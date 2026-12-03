import Link from "next/link";

import type { Scoreboard } from "@/lib/data";
import { diff, score, usd } from "@/lib/format";

export function ScoreStrip({ s }: { s: Scoreboard }) {
  const agent = s.rows.find((r) => r.row === "agent")!;
  const rules = s.rows.find((r) => r.row === "b1plus")!;
  const lead = s.paired.find((p) => p.against === "b1plus" && p.score === "cause type")!;
  const met = lead.mean >= s.target.value;
  const items = [
    { label: `Kind of cause, ${agent.label}`, value: score(agent.cause!.mean) },
    { label: `Kind of cause, ${rules.label}`, value: score(rules.cause!.mean) },
    { label: "Is the number wrong? (triage)", value: score(agent.triage!.mean) },
    { label: "Cited queries that re-run", value: score(agent.validity!.mean) },
    { label: "Cost per investigation", value: usd(agent.usd!) },
  ];
  return (
    <div className="flex flex-col gap-6">
      <p className="max-w-3xl text-lg leading-snug text-balance">
        On {s.cases.heldout} held-out cases, built and sealed before any were seen, Sherlog{" "}
        {met ? "met" : "missed"} its target: to beat {rules.label.toLowerCase()} on the kind of cause by{" "}
        {diff(s.target.value)}. Its lead is {diff(lead.mean)} [{diff(lead.low)},{" "}
        {diff(lead.high)}].
      </p>
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-border bg-border sm:grid-cols-5">
        {items.map((it) => (
          <div key={it.label} className="flex flex-col gap-2 bg-background p-4 last:col-span-2 sm:last:col-span-1">
            <dt className="font-mono text-[11px] leading-snug text-dim uppercase">{it.label}</dt>
            <dd className="font-display text-3xl font-bold tabular-nums [font-stretch:75%]">
              {it.value}
            </dd>
          </div>
        ))}
      </dl>
      <Link href="/scoreboard" className="text-sm text-primary hover:underline">
        The full scoreboard, with every row and interval →
      </Link>
    </div>
  );
}
