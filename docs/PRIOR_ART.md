# PRIOR_ART.md — what exists, and what Sherlog does differently

Written before any code (Nov 29, 2026). The idea of an agent that explains why
a metric moved is not new. This file records what earlier projects and papers
did, where they fall short, and the design choice each gap led to.

## Review

| Prior work | What it did well | Where it falls short | What Sherlog does instead |
|---|---|---|---|
| **WhyChain** (hackathon 2026, same Olist data) | Code computes the numbers, not the model. Re-runs cited queries. Found the March 2018 delivery crisis and ruled out a postal strike as a red herring. Human approval, traces. | 18 questions, each run once. Scoring is keyword matching (the author calls it crude). No comparison against simpler baselines. No confidence intervals. No dollar cost. Checks for prompt injection but reports no attack tests. One model provider. | About 44 cases, each run 3 times. Structured scoring (segment match, not keywords). Three baselines. Confidence intervals. Cost per investigation. Injection attack cases with reported results. A held-out set. |
| **Sumit99589/whydunit** (hackathon 2026) | Strong statistics (Shapley attribution, bootstrap intervals). "No proof, no finding" rule. Verdicts include "no real drop" and "measurement problem." | All data is synthetic. Published results are from the mode with no LLM calls. No LLM-only baseline. Abstention tested on 2 cases. No mix-shift trap. No injection tests. Per the research report, its live demo logged repeated "demo is down" issues for a month. | Real data plus real events. Results reported for the actual agent. Four or more "no real anomaly" cases. Mix-shift trap cases. A public demo that cannot go down (static replay of recorded runs). |
| **"Why Do AI Agents Systematically Fail at Cloud RCA?"** (arXiv 2602.09937, 2026) | Measured failure types across five models on the full OpenRCA benchmark. | Found hallucinated interpretation in 71.2% of runs, incomplete exploration in 63.9%, and symptom-mistaken-for-cause in 39.9%, at similar rates for every model. Concluded prompt changes alone cannot fix this. | Fix it in the architecture, not the prompt: numbers come only from code; an adjudicator re-runs every cited query; the top-ranked segments must be tested or explicitly dismissed; timing must fit before a cause is accepted. |
| **OpenRCA 2.0** | Named "ungrounded diagnosis": right answer, no verified evidence behind it. | — | "Evidence validity" is a metric. Target is 100%. Anything less blocks a merge. |
| **Amplitude's analytics-agent evaluation** (Feb 2026) | Published a task framework. Says a good diagnostic answer states when no clear root cause can be found. | Self-scored on a closed test set. | Open case files anyone can re-run. Abstention is a scored requirement. |
| **Classical attribution methods** (Adtributor, Squeeze, RiskLoc) | Fast, deterministic, well studied. | Adtributor assumes the cause sits in one dimension. None can read a metric definition or an event calendar. | Use an Adtributor-style ranker as a tool the agent calls, and also as a baseline the agent must beat. |
| **Generic LangGraph RCA portfolio repos** | Read-only SQL guards, human approval, CI gates. | Mostly server/infra incidents. Few use real events or classical baselines. | Business metrics, real events, classical baseline. |
| **All of the above, on ownership** | WhyChain and whydunit both propose actions or fixes. | Going by their READMEs, neither scores whether a problem was sent to the right team, and neither covers dashboard-logic bugs or unit/currency changes. | Cause-type and owner routing are scored metrics (section 4). |

## Research findings the design leans on

- **Root-cause agents misread their own results.** "Why Do AI Agents Systematically Fail at Cloud RCA?" (arXiv 2602.09937, 2026) ran five models on the full OpenRCA benchmark: hallucinated interpretation in 71.2% of runs, incomplete exploration in 63.9%, symptom mistaken for cause in 39.9%, at similar rates for every model. Its conclusion: this needs architectural checks, not better prompts.
- **Right answer, no evidence.** OpenRCA 2.0 names "ungrounded diagnosis" as a failure mode. Sherlog's evidence-validity metric targets it directly.
- **Abstention is part of a good answer.** Amplitude's analytics-agent evaluation (Feb 2026) says a good diagnostic answer states when no clear root cause can be found.
- **Classical attribution is strong but narrow.** Adtributor-style ranking is fast and deterministic but assumes the cause sits in one dimension and cannot read a definition or a calendar. Sherlog uses it as a tool and as a baseline to beat.
- **No widely used labeled benchmark exists for business-metric root cause** (existing ones cover server telemetry or generic data analysis), which is why Sherlog ships its own labeled cases.

**Lessons from my own earlier projects** (worth saying out loud in interviews):
- Projects built fast with a coding agent are hard to explain later. → Each decision goes in `DECISIONS.md` before the code exists, and I explain each module back before it merges.
- Projects with a big first milestone get dropped. → A thin end-to-end run on one case works by day 3.
- A demo that depends on live services breaks. → Public demo is a replay of saved runs.

## Limits of this review

- WhyChain's and whydunit's results are self-reported in their READMEs.
- Commercial products (Amplitude, Databricks Genie, Snowflake Cortex Analyst, Tellius, Tinybird Birdwatcher) were surveyed from public pages, some written by competitors.
- A lablab.ai entry called "Why Agent" could not be confirmed.

## Sources

- WhyChain: https://github.com/Dakshhhhh-ops/whychain
- whydunit: https://github.com/Sumit99589/whydunit
- Cloud RCA failure study: https://arxiv.org/abs/2602.09937
- Amplitude evaluation: https://amplitude.com/blog/ai-analytics-agents-task-based-evaluation
- Olist dataset: https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
