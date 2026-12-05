"use client";

// The live airline replay, one simulated day at a time (D-082, D-084): pick a day, or play
// the run, and see what landed, what moved and what Sherlog did. Nothing animates: playing
// only moves the clock forward, one day per step, and stops at the last day.
import { useEffect, useState } from "react";

import { ActionCard } from "@/components/airline/ActionCard";
import { AirlineChart } from "@/components/airline/AirlineChart";
import { DayStrip } from "@/components/airline/DayStrip";
import { Button } from "@/components/ui/button";
import { type Action, airline, type Day, metricLabel, statusText, valueText } from "@/lib/airline";
import { dayLabel, shortDay } from "@/lib/format";
import { cn } from "@/lib/utils";

const STEP_MS = 1400; // how long each day stays on screen while playing
const { days, stories } = airline;
// The page opens on the first story, the planted data bug it caught (D-085).
const first = stories[0];

/** What the day's own answer was, and how it scored: said plainly, even when it was wrong. */
function outcome(a: Action): string {
  const who = a.kind === "paid" ? "The paid investigation" : "The statistics alone";
  const said = a.abstained ? "gave no answer" : `answered ${a.cause}`;
  return a.verdict ? `${who} ${said}: scored ${a.verdict}.` : `${who} ${said}.`;
}

function lede(d: Day): string {
  const story = stories.find((s) => s.day === d.day);
  if (story) {
    const a = d.actions.find((x) => x.metric === story.metric);
    return `${story.title}. ${story.text}${a ? ` ${outcome(a)}` : ""}`;
  }
  const moved = Object.values(d.metrics).filter((m) => m.status === "moved").length;
  const paid = d.actions.filter((a) => a.kind === "paid").length;
  const stats = d.actions.length - paid;
  if (!moved && d.actions.length)
    return "Every number inside its normal range. An incident still open was checked by statistics alone.";
  if (!moved) return "A quiet day: every number inside its normal range, nothing to investigate.";
  const what = [
    paid && `${paid} paid investigation${paid > 1 ? "s" : ""}`,
    stats && `${stats} answered by statistics alone`,
  ].filter(Boolean);
  return `${moved} of ${Object.keys(d.metrics).length} numbers outside their normal range${
    what.length ? `: ${what.join(", ")}` : ""
  }.`;
}

export function AirlineReplay() {
  const [at, setAt] = useState(() => Math.max(0, days.findIndex((d) => d.day === first?.day)));
  const [metric, setMetric] = useState(first?.metric ?? airline.metrics[0].name);
  const [playing, setPlaying] = useState(false);
  const last = days.length - 1;

  useEffect(() => {
    if (!playing) return;
    const t = setTimeout(() => {
      setAt(at + 1);
      if (at + 1 >= last) setPlaying(false);
    }, STEP_MS);
    return () => clearTimeout(t);
  }, [playing, at, last]);

  // A link can open the page on a day: /airline/#<day>, as the home page's "a case it got
  // wrong" does. A story day also selects that story's number.
  useEffect(() => {
    const open = () => {
      const i = days.findIndex((d) => d.day === window.location.hash.slice(1));
      if (i < 0) return;
      setPlaying(false);
      setAt(i);
      const story = stories.find((s) => s.day === days[i].day);
      if (story) setMetric(story.metric);
    };
    open();
    window.addEventListener("hashchange", open);
    return () => window.removeEventListener("hashchange", open);
  }, []);

  const day = days[at];
  const m = day.metrics[metric];
  const actions = [...day.actions].sort((a, b) => Number(b.kind === "paid") - Number(a.kind === "paid"));
  const pick = (i: number) => {
    setPlaying(false);
    setAt(i);
  };

  return (
    <>
      <header className="page-width grid gap-12 pt-14 pb-10 sm:pt-20 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)] lg:items-end">
        <div>
          <h1 className="font-mono text-xs tracking-[0.2em] text-dim uppercase">
            Historical airline replay · US airlines, real flights, one day at a time
          </h1>
          <p
            className="mt-5 inline-flex items-center gap-2 rounded-sm border border-border px-2 py-1 font-mono text-xs tracking-wider text-primary uppercase"
            aria-live="polite"
          >
            <span className="size-1.5 rounded-full bg-primary" aria-hidden />
            Simulated clock · {dayLabel(day.day)} · day {at + 1} of {days.length}
          </p>
          <p className="mt-6 font-display text-7xl leading-[0.9] font-black [font-stretch:62%] sm:text-9xl">
            {valueText(metric, m.value)}
          </p>
          <p className="mt-3 text-lg text-muted-foreground">
            {metricLabel(metric)} ·{" "}
            <span className={cn(m.status === "moved" && "text-primary")}>{statusText(m.status)}</span>
            {m.low !== null && m.high !== null && (
              <span className="text-dim">
                {" "}
                (normal: {valueText(metric, Math.max(0, m.low))} to {valueText(metric, m.high)})
              </span>
            )}
          </p>
          <p className="mt-6 max-w-2xl text-xl leading-snug text-balance sm:text-2xl">{lede(day)}</p>
        </div>

        <div className="flex flex-col gap-6">
          <DayStrip days={days} at={at} onPick={pick} />
          <div className="flex flex-wrap gap-2">
            <Button
              size="lg"
              className="px-4"
              onClick={() => {
                if (!playing && at >= last) setAt(0);
                setPlaying(!playing);
              }}
            >
              {playing ? "Pause" : at >= last ? "Play again from the start" : "Play the days"}
            </Button>
            <Button variant="outline" size="lg" disabled={at === 0} onClick={() => pick(at - 1)}>
              Day before
            </Button>
            <Button variant="outline" size="lg" disabled={at === last} onClick={() => pick(at + 1)}>
              Day after
            </Button>
          </div>
          <div>
            <p className="font-mono text-[11px] tracking-wider text-dim uppercase">Days worth opening</p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              {stories.map((s) => {
                const on = s.day === day.day;
                return (
                  <button
                    key={s.day}
                    type="button"
                    aria-pressed={on}
                    onClick={() => {
                      pick(days.findIndex((d) => d.day === s.day));
                      setMetric(s.metric);
                    }}
                    className={cn(
                      "rounded-lg border px-3 py-2 text-left outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      on ? "border-primary bg-card" : "border-border hover:bg-card",
                    )}
                  >
                    <span className={cn("block text-sm font-semibold", on && "text-primary")}>{s.title}</span>
                    <span className="block font-mono text-[11px] text-dim">{shortDay(s.day)}</span>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </header>

      <section className="page-width grid gap-6 py-10 lg:grid-cols-[minmax(0,7fr)_minmax(0,5fr)]">
        <div className="rounded-lg border border-border bg-card p-4 sm:p-6">
          <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-mono text-xs tracking-[0.2em] text-dim uppercase">
              {metricLabel(metric)}, by day
            </h2>
            <div className="flex flex-wrap gap-1" role="group" aria-label="Which number to draw">
              {airline.metrics.map((x) => (
                <Button
                  key={x.name}
                  size="sm"
                  variant={x.name === metric ? "secondary" : "ghost"}
                  aria-pressed={x.name === metric}
                  onClick={() => setMetric(x.name)}
                >
                  {x.label}
                </Button>
              ))}
            </div>
          </div>
          <AirlineChart days={days} metric={metric} at={at} />
        </div>

        <div className="rounded-lg border border-border bg-card p-4 sm:p-6">
          <h2 className="mb-5 flex items-baseline justify-between gap-3 font-mono text-xs tracking-[0.2em] text-dim uppercase">
            The day&apos;s log
            <span>
              {shortDay(day.day)}
            </span>
          </h2>
          <ol className="flex flex-col gap-2 font-mono text-xs leading-relaxed">
            {day.log.map((line, i) => (
              <li
                key={i}
                className={cn(
                  "border-l-2 pl-3",
                  /outside its normal range|waiting for approval|planted/.test(line)
                    ? "border-primary text-foreground"
                    : "border-border text-muted-foreground",
                )}
              >
                {line}
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="page-width py-10" aria-labelledby="actions">
        <p className="font-mono text-xs tracking-[0.2em] text-dim uppercase">{dayLabel(day.day)}</p>
        <h2 id="actions" className="mt-3 font-display text-4xl leading-none font-bold [font-stretch:75%] sm:text-5xl">
          What Sherlog did
        </h2>
        {actions.length ? (
          <div className="mt-8 grid gap-6 md:grid-cols-2">
            {actions.map((a) => (
              <ActionCard key={`${a.metric}-${a.incident}`} a={a} />
            ))}
          </div>
        ) : (
          <p className="mt-6 text-lg text-muted-foreground">
            Nothing: no number was outside its normal range, so there was no incident to work on.
          </p>
        )}
      </section>
    </>
  );
}
