# Rules first, on the site — design

Date: 2026-12-03. Gameplan step 3 (the outside review's idea 8, the first part). Decision entry
to come: D-089.

## Intent and why

A visitor should see in seconds what Sherlog adds over plain rules. Today each story page
replays Sherlog's investigation and ends on its verdict, but never shows what the rules alone
said about the same alert; the airline page compares the two only as totals across days. The
v2 and free-SQL results say Sherlog's edge is judgement (not being fooled, proven answers),
not speed or raw accuracy. Showing the rules' answer first, then Sherlog's report landing
beside it with "agrees" or "overrules", makes that edge, or its absence, visible case by case.
The owner chose: on the site only (not a change to Sherlog's CLI or tool), inside the pages
people already see (not a new page).

## Goals

- Each story page opens with the rules' answer for that alert and how long it took; when
  Sherlog's verdict lands, it says whether it agrees with the rules or overrules them, and how
  long Sherlog took.
- On the airline page, each day with a paid investigation shows the statistics-only answer for
  the same day and metric first, then Sherlog's.
- Every number from saved runs or from code run at export; nothing typed.

## Non-goals

- Changing Sherlog itself (CLI, the MCP tool, `agent/`).
- The rest of idea 8 (streaming tool-call cards, a hypothesis tree): the story pages already
  replay the log and strike out suspects.
- A new page, or a table of disagreements across all cases.

## Anti-goals

- A fifth animation. The site is capped at four (GAMEPLAN section 11); the rules card is static
  and present from the start, Sherlog's report still arrives through the existing log reveal.
- Making the rules look worse or better than they are: the rules' answer is computed by the same
  code the scoreboard's "Rules only" row uses (B1+, `agent.runner.run_b1`), on the same case.
- Typed digits in `.tsx` (the site test forbids them).

## Constraints

- $0: no model calls. Static Next.js export; no backend.
- Every number comes from data files written by `scripts/export_site_data.py` and
  `scripts/export_airline_data.py`.
- Reduced motion respected (nothing new moves).
- Simulated things say so (the airline incidents' planted faults already do).

## Approaches considered

- **A. Inside the existing pages (chosen by the owner).** A rules card at the top of each story
  page and on each paid airline day; Sherlog's verdict gains an "agrees / overrules" line.
- **B. A new "Rules first" page:** a table of every case where the two disagreed. Better for a
  careful reader, does nothing for a 30-second visitor. Not chosen.
- (Earlier choice) **In Sherlog itself** (the tool returns the rules' answer first): real for
  users but changes `agent/` and is invisible on the site. Not chosen.

## The design

**Story pages (`/` and `/replay/<slug>`).**

- Export: for each story, run `run_b1` on the story's case (the same built case the agent's
  saved run used) and keep its answer: cause type, first segment (dimension = segment) if any,
  first owner, and the verdict wording the site already uses for a cause type.
- Times, both from the story's saved trace (the same run, the same machine; nothing changes
  between exports): the rules' time is the sum of the `ms` of the rules' stages in that run
  (baseline through the rules' answer, the stages B1+ runs); Sherlog's time is the whole log.
  The card says "The rules, in N s"; the verdict says "Sherlog's report, N s in all". These are
  real: on Olist the rules take tens of seconds (the scan and attribution), not the "about 2
  seconds" idea 8 imagined, and the page says so by showing the numbers.
- Agreement, decided in code at export, one of three: "agrees" when the cause type and the first
  owner are the same; "overrules" otherwise, with a short line naming what changed (for example
  "rules: no real change; Sherlog: external event, commercial-analytics"); "no answer" when
  Sherlog abstained (the rules' answer then stands alone, and the page says Sherlog declined to
  name a cause). If the rules named no cause and Sherlog did, that is "overrules".
- Page: a "The rules, in N s" card above the graph, showing the rules' verdict and owner. The
  existing verdict block gains one line: "Sherlog, in N s: agrees with the rules" or "overrules
  the rules: ...".

**Airline page (`/airline`).**

- A fresh model-off replay at current code (free, about 90 s) replaces r001 as the statistics
  run, so the statistics answer comes from today's rules, the same code as Sherlog's run and the
  scoreboard's rules-only row (r001 predates D-083). If its tally differs from r001's published
  one, the page shows the new tally and the BUILD_LOG says why.
- Export: for each paid action in the model run (r002), the statistics-only action for the same
  day and metric from that run: its cause, owner, verdict against the expected answer, and
  seconds. Agreement as above, three ways (5 of the 17 paid days are Sherlog abstaining: "no
  answer", not "overrules").
- Page: in each paid action's card, the statistics answer first ("Statistics alone: ... ·
  right/wrong"), then Sherlog's, which it already shows, with "agrees" or "overrules".
- If the model-off run is missing for a day, the card shows Sherlog's answer as today.

**Data shapes (in `site/lib/data.ts`).**

- Replay: `rules: { cause_type, label, segment | null, owner | null, seconds }`,
  `agreement: { kind: "agrees" | "overrules" | "no answer", text: string }`, `seconds` (Sherlog's).
- Airline action: `statistics: { cause, owner, verdict, seconds } | null`,
  `agreement: { kind: "agrees" | "overrules" | "no answer" } | null`.

**Docs.** A D-089 entry before code; a GATES walkthrough; BUILD_LOG; README's site paragraph
if it describes the story pages.

## Calls made after the builder check (mine, for the owner to check)

1. **Times come from the saved trace**, not a fresh run at export: the rules' stages within
   Sherlog's own run, and the whole run for Sherlog. A fresh run would contradict the log printed
   below it and change on every export. It also shows honestly that the rules take tens of
   seconds on Olist, not two.
2. **A third state, "no answer"**, for Sherlog abstaining: declining is not overruling, and it is
   5 of the 17 paid airline days.
3. **A fresh model-off airline replay** at current code (free) instead of r001, which ran before a
   rules change (D-083); any change to the published statistics tally is shown and logged.

## Left to the builder

- The exact card wording and styling, within the site's existing components and the design
  system (`impeccable` review at the end).
- Where in `export_site_data.py` the rules' answer is computed (beside `_replay`).
- How the airline export matches actions across the two runs (same day and metric).
