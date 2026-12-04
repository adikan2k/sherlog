# v4: the confidence number, D-087's blind test, the quiet weeks (D-092)

Reading (D-092): The number beats the levels.
D-087 (its own rule): keep D-087.
Both kept: the number is shown only if arm B also meets the primary and the guard. Arm B: The number ranks better but is not calibrated. So the number is not shown.

Level rates from the open fit: medium 0.36, high 0.75.

## The number on arm A (the agent at v4-freeze; the reading)

- Primary (levels' Brier minus the number's, per case): +0.098 [+0.063, +0.137].
- Guard (calibration error, at most 0.10): 0.078, met.
- Reading: The number beats the levels.
- Runs with a claim and a number: 171 of 174; right 137.

Reliability (mean p, share right, runs):

| mean p | share right | runs |
|---|---|---|
| 0.37 | 0.44 | 34 |
| 0.68 | 0.85 | 34 |
| 0.82 | 0.88 | 34 |
| 0.89 | 0.82 | 34 |
| 0.97 | 1.00 | 35 |

Accuracy at coverage (abstentions are never covered):

| answers kept | by the number | by the levels |
|---|---|---|
| 100% | n/a | |
| 80% | 0.88 | |
| 60% | 0.90 | |
| 80% (high only) | | 0.79 |
| 98% (high or medium) | | 0.80 |

Under 0.5 (would read inconclusive): 17 of 171 runs; the rest are right 0.89 of the time, those under it 0.00.

| family | runs | mean p | share right |
|---|---|---|---|
| v2: which segment | 48 | 0.76 | 0.67 |
| v2: the note explains it | 15 | 0.93 | 1.00 |
| v2: decoy note | 24 | 0.81 | 0.92 |
| v2: quiet week, loud note | 30 | 0.70 | 0.80 |
| quiet week | 30 | 0.69 | 0.93 |
| business, no trace | 12 | 0.53 | 0.33 |
| pipeline_data_bug | 12 | 0.82 | 1.00 |

## The number on arm B (D-087 re-applied; reported)

- Primary (levels' Brier minus the number's, per case): +0.082 [+0.052, +0.117].
- Guard (calibration error, at most 0.10): 0.113, failed.
- Reading: The number ranks better but is not calibrated.
- Runs with a claim and a number: 171 of 174; right 146.

Reliability (mean p, share right, runs):

| mean p | share right | runs |
|---|---|---|
| 0.43 | 0.62 | 34 |
| 0.74 | 0.91 | 34 |
| 0.83 | 0.74 | 34 |
| 0.91 | 1.00 | 34 |
| 0.98 | 1.00 | 35 |

Accuracy at coverage (abstentions are never covered):

| answers kept | by the number | by the levels |
|---|---|---|
| 100% | n/a | |
| 80% | 0.91 | |
| 60% | 0.92 | |
| 80% (high only) | | 0.85 |
| 98% (high or medium) | | 0.85 |

Under 0.5 (would read inconclusive): 10 of 171 runs; the rest are right 0.91 of the time, those under it 0.00.

| family | runs | mean p | share right |
|---|---|---|---|
| v2: which segment | 48 | 0.87 | 0.85 |
| v2: the note explains it | 15 | 0.93 | 1.00 |
| v2: decoy note | 24 | 0.81 | 0.92 |
| v2: quiet week, loud note | 30 | 0.70 | 0.80 |
| quiet week | 30 | 0.69 | 0.93 |
| business, no trace | 12 | 0.53 | 0.33 |
| pipeline_data_bug | 12 | 0.82 | 1.00 |

## The agent's answers in each arm (mean over runs)

| arm | where top 1 | owner, as scored | owner, by the report's top segment |
|---|---|---|---|
| arm A | 0.79 | 0.84 | 0.80 |
| arm B | 0.84 | 0.87 | 0.87 |

## Quiet weeks (reported, not targeted)

| row | false-alarm rate [95% interval] |
|---|---|
| agent | 0.13 [0.02, 0.28] |
| b1plus | 0.10 [0.00, 0.25] |

## D-087's blind test (owner counted by the report's top segment in both arms)

- Paired runs: 174; wrong to right: 12; right to wrong: 0.
- Runs lost by family: none.
- Verdict: keep D-087.
