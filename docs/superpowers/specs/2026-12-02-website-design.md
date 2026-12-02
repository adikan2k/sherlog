# The website (design, 2026-12-02)

**Status:** for the owner's approval, revised after the builder check. Nothing is built until it is approved.
**Owner's choices (2026-12-02):** the gameplan's full stack (Next.js, Tailwind, shadcn/ui,
Motion, anime.js v4, Magic UI / React Bits pieces sparingly); hosted on Vercel; the
emilkowalski animation skills and the impeccable design-review plugin installed (both done).

## 1. Intent

A public site that shows, in under a minute, what Sherlog does: an alert comes in, the
investigation runs, wrong theories are struck out with their reasons, and a verdict is
routed to the owning team, waiting for a person. Then the honest scoreboard and what it gets
wrong. It is for founders and hiring managers looking at the project (the outside review's
"there is nothing to look at"), and it becomes the frame for the demo video.

Direction D from the design canvas (GAMEPLAN section 11) is the look:
dark ground `#0B0D10`, light text `#ECEEF1`, one amber accent `#FFB020`, no gradients, no 3D;
Archivo (condensed, heavy) for the giant number and headings, Inter for body, JetBrains Mono
for labels, the log and data.

## 2. Goals, non-goals, anti-goals

**Goals**
- Replay one real saved investigation, step by step, with every number drawn from the saved
  run files or code run over the data.
- The four animations of section 11, and nothing else that moves; every one off under
  `prefers-reduced-motion`, and the page reads fully without them.
- Pages: the replay (home), the scoreboard, what it gets wrong, and the architecture.
- Works at phone width (375 px) and desktop (1440 px); keyboard and screen-reader usable.
- A static build (no server, no API key, no model call at view time), deployable on Vercel.

**Non-goals**
- Running investigations live from the site (the MCP server and the CLI do that).
- A CMS, accounts, analytics, or a contact form.
- The demo video and the mock Slack delivery (separate week-5 items; the approve button here
  only shows the message that would be sent).

**Anti-goals**
- Any number typed by hand into a page. The mockup's −38%, "five explanations", "late
  deliveries doubled" and "operations and leadership" are not what the run shows and do not
  appear.
- A run edited to look better, or two runs mixed into one replay.
- Generic AI-site patterns (gradient washes, glowing cards, emoji); impeccable checks for them.

## 3. The replay: which run, and what each section shows

**The case:** the Brazilian truckers' strike, orders for the week of 2018-05-21 (dev case
`real-002`; a real event, so the cause is "consistent with", never "proven"). The site
replays **run 1 of 3** (`real-002_agent_r0.json`, the first run) as saved, and says so: the
first run, so no run was picked for looking good. The exporter also reads runs 2 and 3 and
states, from their records, that all three reached the same verdict (external event, high
confidence). Run 1 has the three suspects (the strike supported; a business change from the
change log ruled out; "no real change" left open), 14 tool calls and 12 loop steps.

| Section (direction D) | What it shows | Where every value comes from |
|---|---|---|
| Hero | the giant change, **−47.3%**, orders, week of 2018-05-21; one line; two buttons (replay, open report) | `baseline.change` in the run file |
| Graph | weekly orders for the 20 weeks before and 4 after, the alert week marked, the strike start (2018-05-21) marked | code: `agent.metrics.weekly_series` over the Olist database, exported once |
| Investigation log | one line per stage, in the order the run trace records them, with the stage's real duration; under the test loop, one line per tool call; then every cited query re-run, verdict waiting for approval. Only what was recorded: the model's rule-out is shown as "the agent ruled out h2 during the test loop" (h2's label is set there), not as a numbered step, because the step itself was not saved | the run's trace (`traces/real-002_agent_r0.jsonl`: node, duration) and the run file's `checks`, `reconcile`, `scan`, `tool_calls`, `adjudication`; line text written by code from those fields |
| The suspects | each theory with its state and the reason beside it. **Code's checks first**, each marked as code's: a broken pipeline (struck: every data check passed, counted from `checks`), a dashboard change (struck: the dashboard matches the definition, from `reconcile`). **Then the hypotheses**: the photo-refresh business change, struck, with **code's own test result** as the reason (putting those segments back does not bring the total back: its `put_it_back` evidence); "no real change", **not struck but left open** in a muted style, because code labelled it unclear (the total left its band). **The strike last, in amber**, supported. The model's own rule-out note is not shown: it contains a number the model typed | `checks`, `reconcile`, `hypotheses` (label, `cause_type`), the `put_it_back` evidence each cites |
| Verdict and routing | "External event: the number is right." The report text, the owner (commercial-analytics) and the routing reason; an approve button that reveals the message the deliver step would write, marked simulated | `answer`, `routing`, the deliver step's message format |
| Scoreboard strip | held-out cause type for the agent and B1+, triage, validity, cost per investigation, with a link to the full scoreboard | `evals/results/heldout_olist.md`, `heldout_olist_columns.md` |

The graph marks one point: the alert week and the strike's start are the same Monday
(2018-05-21). The strike's date comes from `context/olist/events.yaml` (a real event with its
source), not from the model's hypothesis.

## 4. The other pages

- **Scoreboard:** the held-out table (all six rows, cause type, where, owner, triage, cost),
  the paired differences against B1+, the error kinds, and the second-dataset table; the
  missed +0.15 target stated first. Sources: `heldout_olist.md` (the run of record, and its
  latency, the first measured without saved replies), `heldout_olist_columns.md` (triage and
  error kinds), `heldout_olist_cascade.md` (the cascade row, labelled an add-on, not blind) and
  `transfer_online_retail.md`. The +0.15 target is not in any result file: the exporter holds
  it as a constant with its source named (D-059).
- **What it gets wrong:** the failure log as cards, newest first, each with what broke, the fix
  and the before and after text as written (F-001 to F-024, from `docs/FAILURES.md`). An
  "update" paragraph that sits outside its entry is attached to the entry it names; a field an
  entry does not have is left out, not filled in.
- **Architecture:** the investigation flow (the README's three stages), what is code and what
  is the model, the guardrails, and the MCP path.

## 5. Motion: four animations, nothing else

1. **The number counts down on load** (hero): 0 to −47.3% in about 900 ms, ease-out.
2. **The graph line draws itself; the dip pulses once** (anime.js path drawing).
3. **The log types out line by line** (Motion, staggered).
4. **On scroll, a line strikes through each wrong theory; the last one turns amber**
   (anime.js, scroll-linked).

Under `prefers-reduced-motion: reduce`, every element renders in its final state: the full
number, the full line, every log line, every strike-through. The emilkowalski skills
(`animate`, `review-animations`) guide the values; nothing else on the site moves.

## 6. Build, data and repository layout

- **`site/`**, a Next.js app (App Router, TypeScript), `output: "export"` (a static build),
  Tailwind, shadcn/ui for buttons and tables, Motion, anime.js v4. Magic UI / React Bits only if
  a piece fits (for example the number counter); each one used is named in the decision.
  Fonts from Google Fonts via `next/font`.
- **`scripts/export_site_data.py`**: the only place site data comes from. It reads the chosen
  run file, the result reports and `docs/FAILURES.md`, computes the weekly series with
  Sherlog's own code, and writes `site/data/*.json` (committed). Unit-tested in `tests/`; the
  JSON records which run file and which result file each value came from.
- **No number in a component:** every number a reader sees, whole numbers included ("run 1 of
  3", "14 checks", "20 weeks"), comes from `site/data/`. A test fails if any text a page shows
  (JSX text, and string props such as `aria-label` and `title`) contains a digit; class names,
  sizes and animation durations are not shown text and are not checked.
- **Olist's licence:** the site credits the dataset and its CC BY-NC-SA 4.0 licence in the
  footer.
- **Checks:** `next build` succeeds with no type errors; the pages are looked at in the browser
  pane at 375 px and 1440 px (the gameplan names Playwright MCP; the built-in browser does the
  same without a new tool); the impeccable plugin's review and `review-animations` run before
  hand-over; the CI workflow gains a job that builds the site.
- **New dependencies (npm, under `site/` only):** next, react, react-dom, typescript,
  tailwindcss, motion, animejs, the shadcn/ui pieces copied in (shadcn copies source, it is not
  a runtime package), and any Magic UI / React Bits piece used.

## 7. Hosting

Vercel, the owner's account, free Hobby tier: the owner signs in, imports the GitHub repository
and sets the root directory to `site/`; after that each push to main deploys. Publishing makes
it public, so the first deploy is the owner's step. Until then the site runs locally
(`npm run dev` under `site/`).

## 8. What is decided, and what is the builder's call

**Decided by the owner:** the stack, Vercel, the two skill packs.

**The builder's calls, unless the owner objects on reading this:**
- the strike week as the one replayed case, from run 1 of 3 (the first run), stated on the page;
- code's own checks shown as the first suspects, marked as code's, beside the hypotheses;
- each struck-out hypothesis shows code's test result as its reason, never the model's note;
  "no real change" is shown open, not struck, as code labelled it;
- the log shows only recorded events; the model's rule-out is named by its effect, not as a step;
- the strike's date from the event calendar, not from the model;
- the builder check (a fresh reviewer read this document against the code and the saved run)
  raised seven points; each is settled above;
- four pages (replay, scoreboard, what it gets wrong, architecture); "all cases" left for later;
- the browser pane in place of Playwright MCP;
- the approve button shows the simulated message and sends nothing;
- the vendored animation skills stay uncommitted until the owner rules on vendored skills.

**Left to the builder:** component structure, exact spacing, copy within the facts above,
which shadcn pieces, test names.

## 9. Done when

The site builds as a static export; the home page replays run 1 of `real-002` with every value
from `site/data/`; the four animations run and stop under reduced motion; the scoreboard,
failures and architecture pages render from data; it reads at 375 px and 1440 px; impeccable's
review and `review-animations` raise nothing unfixed; the exporter's tests and the
no-number-in-components test pass; CI builds it. The deploy is the owner's step.
