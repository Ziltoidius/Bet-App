# P2 initial goal baseline and benchmark

P1's clock correction and G1 verification are recorded in the
[P1 gate review](../P1/p1_g1_review.md#clock-correction-and-gate-rerun).
This is the first P2 slice under
[roadmap v2.3 §§6 and 9](../Football_Analytics_Master_Roadmap_v2.3.md#6-goal-probability-engine-p2).

## Model A and frozen market contract

[Prematch expectation fitting](../../../bet_app/apps/matches/goal_prematch_history.py)
uses known regulation FT results from the same competition and season.
The initial research configuration uses a ten-match venue-specific
history and five pseudo-matches of league shrinkage. It averages
shrunken home attack and away defense rates for home expected goals,
and away attack and home defense rates for away expected goals.
At least five eligible league results are required. The method and
thresholds are initial research assumptions. Each fit retains input
fixture IDs, team-history sizes and a SHA-256 identity over the method,
target, cutoff and source rows. Strict pre-kickoff availability is
required. Current snapshot update time is used as a conservative
availability cutoff for saved final result rows. This retrospective
fit reconstructs eligible inputs; it does not claim an original
prematch prediction was saved.

[Model A](../../../bet_app/apps/matches/goal_baselines.py) estimates
remaining goals as the frozen combined prematch expectation multiplied
by nominal remaining regulation minutes divided by 90. It treats the
minute-resolution clock as nominal exposure. It does not estimate
stoppage duration yet. At minute 90, during known stoppage, or outside
eligible regulation clock observations it emits an ineligible status.
The total-goals market freezes fixture, observation, model version,
as-of time, full-time period, combined scope and positive decimal
half-point line. Both probabilities share the same Poisson distribution.

The default benchmark line is current total + 0.5, measuring the
probability of another regulation goal. The pure predictor accepts
other positive half-point lines, including current total + 1.5.
Already settled lines, unavailable historical expectations and
unknown or stale score receive explicit statuses. Settlement is a
separate operation on a matching fixture with verified FT goals.
It cannot grade missing or extra-time-inclusive outcomes.

## Deterministic benchmark slots

[Benchmark slot selection](../../../bet_app/apps/matches/goal_benchmark.py)
binds 16 slots per fixture from minute 10 through 85 in increments of
five. The 45′ slot requires a first-half observation. The second-half
slots use their nominal absolute display minute. The first eligible
available observation is permanently selected within the replay.
Integer-minute precision cannot prove a strict 120-second bound at a
displayed offset of two minutes. This research slice accepts a nominal
offset of zero or one minute and records that precision. This is a
conservative interpretation for the initial protocol; validate it
during preregistration. Missed slots and fixtures with only capture
gaps remain in the denominator. Missing prematch inputs leave a bound
slot with a skipped prediction.

Use the existing normalized JSON Lines entry point, with a frozen
expectation JSON array when available:

```sh
.venv/bin/python -m scripts.normalize_p1_observations \
  /path/to/legacy-export.json --legacy-export --run-id archive-for-p2 |
  .venv/bin/python -m scripts.benchmark_p2_goals \
  --expectations /path/to/prematch-expectations.json
```

Expectation rows use `fixture_id`, `home_goals`, `away_goals`,
`evidence_id` and timezone-aware `available_at`. Omitting the
expectation file still produces slot coverage and explicit unavailable
prediction statuses. Optional repeatable `--fixture-id` includes
predeclared cohort members with no saved observations.

## First restored-data research run

Read-only replay of the four manually observed fixtures from the
December 23 local restore. The pre-kickoff cutoff uses the latest
saved final-result update timestamp. The fit excludes the target
fixture and later results. The two La Liga fits each had 32 eligible
league matches and one venue-specific match per team. The other two
fixtures had zero and four eligible league results respectively,
below the chosen minimum.

| Fixture | Expected home | Expected away | Bound / 16 | Predicted | Settled | Exploratory Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1636237 | — | — | 16 | 0 | 0 | — |
| 1654580 | — | — | 16 | 0 | 0 | — |
| 1570489 | 1.740 | 2.339 | 16 | 16 | 16 | 0.0744 |
| 1570484 | 1.490 | 1.922 | 15 | 15 | 15 | 0.0675 |

Coverage is 63 of 64 bound slots, 31 predictions and 32 bound
slots without prematch evidence. One slot was missed. The Brier
values score full-time over current total + 0.5 for just two
fixtures, with multiple correlated observations per fixture. They
are illustrative diagnostics and cannot establish predictive ability
or generalization. The cohort was selected for earlier manual
observation, not a held-out sample.

## Follow-up to the first baseline run

Steps 1 and 2 below are complete in the [paired Model B comparison](p2_model_b_comparison.md).
The development archive and fit configuration are recorded there. The owner approved G2 on December 23. The [validation cohort](../P3/goal_shadow.md) is frozen. Reserve a separate holdout for P6.

1. Fit and validate Model B empirical remaining scoring share using
   only earlier verified scoring histories, explicit period and
   availability cutoffs, and sufficient coverage per cohort. Keep
   Model A unchanged as the comparator.
2. Persist or export paired benchmark records with both models on the
   identical slots and lines. Include misses, skip reasons, final
   outcome availability, Brier, log loss, calibration and fixture
   clustered uncertainty.
3. Freeze the fit configuration, slot tolerance, outcome and comparison
   cohort before the later holdout. Assess market pairing when exact
   settlement period, scope, price and observation timing are available.
4. Complete G2 acceptance and owner review before moving to strategies.

All work in this slice is offline. No model calibration, shadow
strategy promotion or production integration follows from the initial
research run.

## Verification

The focused P1/P2 test run passed 46 cases. The complete matches
suite passed 91 cases on PostgreSQL using a dedicated test database
with migrations enabled and blank live integration credentials.
Ruff, diff checks and an offline command smoke test passed.
