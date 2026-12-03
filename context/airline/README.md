# Company context for the US airline replay (decision D-082)

The flights, dates and public events are **real**. The company around them is **simulated**:
an operations desk that watches every US airline, one desk per airline, and a data-pipeline
team. Nothing here belongs to any airline or to the Department of Transportation.

- `owners.yaml` is hand-written and SIMULATED: the desks above, with a per-airline map that
  routing reads before the dimension's owner.
- `changelog.jsonl` holds harmless SIMULATED background entries, generated from a fixed seed
  by `python -m evals.cli changelog --dataset airline --seed 20261202`. No entry explains the
  storm or any airline's trouble.
- The load log is **real**: the replay writes `pipeline_runs.jsonl` into each run's own
  context folder as it lands each day. Only a planted fault (off by default) is simulated, and
  its line says so.
- `events.yaml` is **real**: US federal holidays and the December 2022 winter storm, each with
  its source and, for the storm, the day it became public.
- The notes in `corpus/airline/` are short summaries of public reporting, each with its source
  and the day it was published; the replay sees a note only from that day. Causes tied to real
  events are "consistent with", not "proven".
