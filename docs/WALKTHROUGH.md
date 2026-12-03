# Sherlog in one page

When a business number moves, Sherlog answers two questions: **is the number wrong, and
whose problem is it?** This page follows one alert through the code. The long version, module
by module, is `docs/GATES.md`; every design choice is in `docs/DECISIONS.md`.

**The one idea.** The model plans and explains. Code computes every number, decides what is
proven, and looks up who owns it. A person approves every report.

## One alert, start to finish

Alert: *orders fell 47.3% in the week of 21 May 2018.*

1. **`agent/graph.py`: the order of work.** `build_graph` wires the steps into a LangGraph
   graph, one node per step, run in a fixed line:
   - Nine code stages (`STAGES` in `agent/runner.py`): did it move (`baseline`), what changed
     (`changes`), is the data healthy (`validate`), does the dashboard match the definition
     (`reconcile`), where did it move (`scan`, `attribute`), what kind of cause (`classify`),
     who owns it (`route`), and a first answer (`answer`).
     These stages alone are the "rules only" row on the scoreboard.
   - Six agent steps: the model proposes causes (`hypothesize`), tests them with tools
     (`test_loop`), code checks the claims (`verify`, `adjudicate`), names the kind of cause
     (`classify_agent`) and writes the report (`draft`).
   - `approve` pauses the graph with LangGraph's `interrupt` until a person answers;
     `deliver` runs only after that. `investigate` is the entry point that runs it all.

2. **`agent/validate.py`: is the number wrong?** Before any business story, six checks on the
   pipelines that feed the metric, for the alert week: every load ran and succeeded, no day is
   nearly empty, no key was loaded twice, no column jumped tenfold, no change in the time of
   day the rows arrive, no change in how many values have cents. A failed check is direct
   evidence of a data bug, and none of them depends on a change log, so they work when nobody
   wrote the change down. *Orders, 21 May 2018: every check passed.*

3. **`agent/tools.py`: how the model touches data.** The model never writes a number. It asks
   for a tool by name (`call_tool`), such as `segment_history`, `compare_weeks`,
   `put_it_back` or `changelog`, and code answers with a small summary. Each answer is stored
   as evidence (`ev-1`, `ev-2`, ...) with its exact queries and rows, so they can be re-run.
   When no tool fits, `run_sql` allows one SELECT, which `agent/guard.py` (sqlglot) rewrites
   with a row limit and refuses unless it reads only allowed tables; the database is opened
   read-only.

4. **`agent/restore.py`: proving a cause.** The "put it back" test: restore the segments a
   cause names to their usual level, and see whether the total comes back. All the way:
   `explains`. At least half way (`PART = 0.5`): `explains_part`. Otherwise
   `does_not_explain`, a symptom of something else. *For the strike week, the model's
   suggestion that refreshed bed-and-bath photos caused it was struck: putting that category
   back still left orders down 45.9%. The strike cause, which touches segments holding 97% of
   orders, brought the drop to 1.7%.*

5. **`agent/llm.py`: the one door to the model.** Every call goes through `complete(schema,
   system, user, step=...)`, which answers from a disk cache when the same call was made
   before, refuses a call that would pass the spending limit, retries dropped connections,
   parses the reply into a Pydantic model and charges the real cost. Tests use `FakeClient`,
   which plays scripted replies and never touches the network.

Then `agent/adjudicate.py` re-runs every query the surviving cause cites and checks each
number comes out the same (validity 1.00 on the sealed cases), the owner comes from a lookup
in `context/<dataset>/owners.yaml`, and the draft waits for a person.

## What the results say, in one breath

Rules alone get the kind of cause right 85% of the time for nothing; a single prompt gets
53%; Sherlog 86%. The target set beforehand (beat the rules by 15 points) was missed and is
published unchanged. The model's job is the written report whose every number re-runs, called
only when the rules cannot answer. Its clearest failure (F-027): on 27 December 2022 it set
aside Southwest, the answer code had found, because a news note explained it.

## Questions to be ready for

- **Why keep the model at all?** Rules get 85% for free, a single prompt 53%; the model writes
  the checkable report, and is best called only when the rules cannot name a cause.
- **Walk me through "put it back".** Step 4 above.
- **Why did it fail on 27 December?** F-027 in `docs/FAILURES.md`: "explained" was read as
  "ruled out". The fix: never let the model rule out a cause the put-it-back test supports.
- **Sealed cases share weeks with the tuning cases. So what?** F-022: the dataset has about 25
  usable weeks, so the cases differ in the change planted, not the week. It tests tuning to
  the cases, not to the weeks.
