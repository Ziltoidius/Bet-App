# G2 decision and P3 local goal pilot

The owner approved G2 on December 23, 2026. [P2 evidence](../P2/p2_model_b_comparison.md)
covers the development archive. Model A remains the reference and Model B
the challenger. G3 is open.

## Frozen validation plan

Take the first 400 distinct monitored fixtures with kickoff at or after
December 23, 2026 12:45 UTC, sorted by kickoff then provider fixture ID.
Use the LiveMatchSample population and the same as-of FT contract as P2.
The separate all-competition GoalSample stream lacks the required frozen
pre-match history for this benchmark. Keep the two denominators separate.

Run `benchmark_goal_models` with `--g2-validation`, an exclusive UTC
`--before YYYY-MM-DD` after result reconciliation and a new `--output`
path. The command refuses a partial cohort. Earlier fixtures contribute
eligible scoring history. Only the selected 400 contribute evaluation
slots. Retain missing observations, skipped predictions and unavailable
outcomes. Archive the printed JSON with the per-slot output. Compare
paired Brier, natural log loss and ten-bin expected calibration error.
All three must decrease before considering B. Review paired fixture
intervals and coverage before a decision. Keep the P6 holdout separate.

## Shadow behavior

The existing local collector calls [typed rules](../../../bet_app/apps/matches/goal_rules.py)
once per stored sample. GOAL_OVER_01 v1.0 uses the three-on-target fallback
over ten minutes. GOAL_OVER_03 v1.1 checks both teams over fifteen minutes.
The pilot retains individual reactive alerts for settlement. The new
[opportunity path](../../../bet_app/apps/matches/goal_opportunities.py)
groups contributors for the same fixture and FT over current goals + 0.5.
These are unpriced observations. The policy owns no notification, has no
live outbox access and requests no additional polls.

In Django admin under Matches, inspect Goal decisions for the action,
each rule's evidence and the reason. Goal opportunities show the frozen
line, anchor, contributors, state and expiry. Goal policy revisions retain
the typed configuration, hash and effective and retirement times.

- One shot on target short with all other conditions met opens a candidate.
  The three-minute lifetime starts at capture. One open opportunity is
  allowed per policy and fixture.
- An advancing minute with changed team statistics can arm a near match.
  A complete rule can confirm directly. A repeated poll cannot confirm
  an open candidate. Late clocks are skipped. Score or period changes
  and lost evidence invalidate the pending opportunity.
- A complete match without a candidate is recorded as reactive. The
  same policy confirms each fixture and line at most once. This differs
  from individual per-strategy alerts, so their counts can differ.
- The next collector cycle expires overdue candidates even without
  another observation for the fixture. Decisions also check expiry.
  The registry row lock serializes decision commit and retirement.
  Retirement invalidates open records immediately. Re-enabling creates
  a new revision after retirement. Previously confirmed records remain
  available. The pilot's separate settlement continues.

## Rollout and checks

Apply migration 0016 following 0015. In local Django shell use
`from bet_app.apps.matches.goal_opportunities import set_goal_policy`
then `set_goal_policy(enabled=True)`. To retire the shadow policy use
`set_goal_policy(enabled=False)`. Keep its tables for audit. The existing
local collector runs every minute with no end date. Disable the Beat entry
`Local goal pilot 2026-12-23` to pause capture and settlement.

A local simulated burst exercised 40 fixtures at 16 successive match
minutes on isolated PostgreSQL. The test ran 640 sequential calls to
`record_goal_sample` in an outer transaction with rollback. It produced
640 decisions and 40 opportunities. Per-sample times were 2.86 ms p50,
4.75 ms p95 and 6.15 ms p99. The slowest 40-fixture batch took 220 ms.
This measures application work and database savepoints. It excludes
provider latency, durable outer commit, broker delay and delivery.

## Remaining G3 work

Review further candidate lead times and outcomes, including unconfirmed
episodes. Validate the synthetic workload against observed peak traffic.
Keep delivery disabled. The simulation does not validate real broker,
provider or Telegram latency.

## Offline reports

Run `just manage evaluate_opportunities` for JSON by episode. Pair only
reactive alerts whose samples have a decision under the same revision,
fixture and FT line. Positive lead seconds mean the anchor preceded the
first paired reactive capture. Multiple episodes can share one settlement.
An expired candidate on a winning market is still expired. Missing paired
settlement supplies no evidence about an unpaired candidate's outcome.

Run `just manage check_alert_parity` for P4. Replay saved forecasts by
fixture, capture time and sample ID. Compare V1 qualifying forecasts and
V3 stored candidates by side, target and version, and yellow thresholds
by forecast version and minute with one alert per fixture. Compare first
sample and probability for corners or target for cards. The yellow key's
last field is a placeholder because target does not affect deduplication.
Missing replay evidence and V3 discrepancies with unknown publication
flags require review. Counts cover the union of alert keys, excluding
mutual non-alerts. Use a stable archive for reproducible comparisons.
This does not validate forecast reconstruction, worker timing or delivery.

## Durable benchmark and simulated outbox

Run against the isolated Django PostgreSQL test database from the repo root.

```sh
docker compose -f docker-compose.local.yml exec -T django /entrypoint env G3_BENCHMARK=1 pytest -qs bet_app/apps/matches/test_goal_outbox.py bet_app/apps/matches/test_goal_alerts.py bet_app/apps/matches/test_goal_opportunities.py
```

On December 23, 20 tests passed. Four threads processed 40 fixtures per
round at minutes 50–65. Each of 640 decisions committed independently with
fsync and synchronous_commit on. The last burst confirmed 40 opportunities
and inserted 40 simulated queue rows in the same transactions. Sample times
including commit were 12.42 ms p50, 28.81 ms p95 and 36.20 ms p99.
The slowest burst was the confirmation round at 233.65 ms. Burst timing
includes worker connection setup and teardown. No external requests ran.

The [simulator](../../../bet_app/apps/matches/test_goal_outbox.py) creates
and drops its own test table. One simulated destination accepts one entry
per confirmed episode. Claims use SKIP LOCKED and a ten-second lease.
A send requires five seconds remaining on both lease and 60-second TTL.
A definite rejection allows one retry after three seconds. Lost claims
before sending are recoverable. An ambiguous send becomes uncertain and
cannot retry automatically. The dispatcher checks the active revision again
before sending. The next sweep suppresses unsent retired work. These timings
are simulation choices. The live shadow path has no dispatcher.
