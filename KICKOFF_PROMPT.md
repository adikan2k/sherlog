# Getting started in Claude Code

## One-time setup (inside Claude Code, in this folder)

```
/plugin install superpowers@claude-plugins-official
```
Then in PowerShell:
```
npx skills add https://github.com/ai-evals-course/evals-skills
npx ctx7 setup --claude
```
Restart Claude Code. Copy `.env.example` to `.env` and add your OpenAI key.
Set a hard spending limit in your OpenAI dashboard before any real run.

Later, when you reach the website (week 5):
```
npx skills@latest add emilkowalski/skills
/plugin marketplace add pbakaus/impeccable
```

## First message to paste

Read CLAUDE.md, docs/GAMEPLAN.md, docs/PRIOR_ART.md and docs/DECISIONS.md.

We're building Sherlog: an on-call analyst agent that works out why a metric
moved, proves it with SQL, and names the team that owns the problem.

First, make the initial git commit of the files that are here.

Then use the brainstorming skill. Ask me questions one at a time to confirm the
design. Push back wherever the gameplan is overcomplicated, risky or unclear,
and challenge the decisions in docs/DECISIONS.md. Write the agreed design to
docs/DESIGN.md.

After I approve the design, use writing-plans to plan **Week 1 only** (gameplan
section 12): load Olist into DuckDB, the metric and owner config files, the
change log and pipeline log, the validation stage, the attribution engine,
inject.py and the first 15 planted cases. The day-3 target is one planted case
running end to end from the command line using statistics only, with no LLM.

For every task:
- Add a docs/DECISIONS.md entry before creating a new module.
- Work test-first, and mock all OpenAI calls in tests.
- Ask me before adding a dependency or a paid service.
- After each module, stop and walk me through it in plain English. I need to be
  able to explain every line in an interview.
