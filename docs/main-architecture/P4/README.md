# P4 legacy parity plan

G4 remains open. Follow [roadmap v2.3](../Football_Analytics_Master_Roadmap_v2.3.md)
and the [legacy audit](../architecture_update_progress.md#legacy-comparator-input-audit).
Keep the existing sender as sole owner. Replay must make no external calls.

1. **Measure coverage.** Extend [check_alert_parity](../../../bet_app/apps/matches/management/commands/check_alert_parity.py)
   beyond the original 427 matching alert keys. Count every fixture with
   LiveMatchSample rows, including fixtures with no forecast or alert.
   Compare two runs on identical data. Keep versions separate.
2. **Freeze the replay inputs.** Pin archive, cutoff, source IDs, team IDs,
   evaluation time, configuration, cooldown and prior alert state. Capture
   historical baseline values and availability, V3 publish flags and yellow
   worker freshness. Mark missing evidence INSUFFICIENT_DATA. Never fill
   historical gaps with today's results. Count unsampled fixtures separately
   against a frozen monitoring roster.
3. **Reconstruct corner decisions.** Compare legacy and normalized adapters
   on identical ordered snapshots. Check V1 recent results, side and threshold,
   V3 quote age, scope, required corners and publication. Compare probabilities,
   first trigger and suppression by fixture, side, target and version.
4. **Reconstruct yellow decisions.** Reproduce latest eligible second-half
   sample selection, rolling windows, known league history, minute-dependent
   thresholds and highest qualifying target. Check one alert per fixture.
5. **Exercise prepared confirmation and isolation.** Replay duplicate and
   corrected inputs, score changes, expiry, retirement and worker retries.
   Verify a fresh confirmation is required and no additional polling, live
   suppression, outbox writes or Telegram calls occur.
6. **Prepare G4 evidence.** Repeat the frozen run twice. Compare per-sample
   traces including eligible non-alerts, skipped inputs and deduplication.
   Report MATCH, EXPECTED_DIFFERENCE, REGRESSION and INSUFFICIENT_DATA by
   version. Require reproducible results, no unresolved regressions and owner
   approval of each intentional difference. Document coverage gaps, rollback
   and the decision before promotion. Then run the [independent review](../roadmap-review/README.md).

## Coverage report

Run `just manage check_alert_parity`. Each fixture row uses the local match
ID. Common coverage means a saved corner forecast or market candidate and
a saved yellow forecast on the same fixture, possibly at different times.
A missing forecast can reflect ineligibility. A fixture without an alert key
on either side does not prove agreement on eligible decisions.

### December 23 baseline

Two reports in one read-only PostgreSQL REPEATABLE READ transaction were
identical. Across 30,695 samples and 560 fixtures, 59 had both market inputs,
207 lacked corner inputs, 476 lacked yellow forecasts and 353 had no alert
keys on either path. The 120 V1 corner, 231 V3 corner and 76 yellow keys
still matched. Next, freeze the roster and classify missing evidence versus
ineligibility before using the 59 shared fixtures for paired evaluation.

## Frozen comparison · December 23

The [archive command](../../../bet_app/apps/matches/management/commands/replay_p4.py)
reads PostgreSQL in one read-only repeatable snapshot. It publishes a new
gzip JSON Lines file under the ignored local db_dumps directory. Keep it
local. The header contains the roster, prediction IDs, first recorded
alerts, missing provenance and rule source hashes. Rows are ordered by local
match, capture time and sample ID. Team IDs and kickoff reflect the match
record at freeze time. They cannot establish the worker's historical mapping.

```sh
# Reproduce the existing report without consulting current match data
just manage replay_p4 --archive db_dumps/p4-20261223.jsonl.gz

# For a new snapshot use a new filename and the corresponding frozen roster
just manage replay_p4 --freeze db_dumps/p4-next.jsonl.gz --roster db_dumps/alert-week-2026-12-21.json
```

Cutoff 2026-12-23 15:41:27.102899 UTC. Archive SHA-256
`aae14600004ccdd7f6534e2453168b1ebcf2bf9dffeb45cd70ecb4e73602215b`.
The 560 sampled fixtures include 59 with both inputs. The weekly roster's
51 fixtures all had future kickoffs. Historical unsampled coverage remains
unknown. Do not use 51 as the historical denominator.

| Component | Result and limits |
| --- | --- |
| V1 corner side forecasts | 21,438 matched. 48 discrepancies across 24 observations on fixture 1654478. |
| V3 corner selections | 1,460 candidates reproduced using saved scopes and quotes. 4,248 complete checks selected none. 10,577 samples lacked at least one quoted scope. Publication was not recorded. |
| V3 yellow forecasts | All 306 reproduced using the archived league average. 36 other qualifying snapshots lack worker selection evidence. Three legacy forecasts remain separate. |

The [replay](../../../bet_app/apps/matches/parity_replay.py) distinguishes
clock and counter gaps, observed window exclusions and regime rejections.
It retains non-monotonic counters and absent lookbacks as insufficient.
Corner probability comparisons allow absolute drift up to 1e-14 across
math libraries only when all other fields and the exact gate agree.
Candidate ranking still uses unrounded probabilities.

### Open discrepancy on fixture 1654478

Provider home 437 and away 435 had one and two corners at minute 47
(sample 13364). The saved forecast assigned two and one. Replaying the
opposite team's counters while keeping the original side baseline reproduces
all 48 differences, including rolling windows. No corner alert was recorded
for this fixture. Keep all differences visible. Do not automatically swap
sides or classify them as approved. Check historical fixture assignment and
prediction provenance, then add prospective identity checks before G4.
The current result covers forecast components. Independent normalized
adapter traces, worker timing, cooldown and delivery isolation remain open.

### Identity investigation · December 23

All 81 stored fixture payloads for 1654478 have Rosario Central (437) at
home and River Plate (435) away. The current Match agrees. The V1 prediction
at 07:13 UTC on December 12 stored 4.00 home and 1.00 away without team IDs.
The 39 saved home forecasts reference prior fixture 1653410 (435 had four
corners). All 39 away forecasts reference 1653411 (437 had one). This puts
the reversal in the historical team association used by the forecasts.
The 24 samples where the numerical replay diverges give 48 side differences.
An equal counter can hide the problem on the other 15 samples. None of
the 35 market snapshots produced a candidate. No corner alert was stored.

[Fixture import](../../../bet_app/apps/matches/fixture_import.py) replaces
both team links on refresh. The match was updated December 16, but that
timestamp does not identify changed fields. No assignment history proves
when or why the reversal occurred. Preserve the fixture for regression
testing and exclude its side-dependent forecasts from validated evidence.
Do not change the original 59-fixture coverage denominator.

### Prospective guard

New V1 and V2 predictions pin ordered provider IDs in baseline_evidence.team_ids.
[Live capture](../../../bet_app/apps/matches/live_match_monitor.py) locks and
rereads the match after polling and compares each prediction independently
with the provider sides and stored match. Inspect fixture._corner_identity
on new samples for the match IDs, pinned IDs and blocked reasons. Missing
or invalid provider IDs, reversed sides and predictions without pinned IDs
block that version. Raw samples and quotes remain available. V3 requires
a valid V1 forecast. Corner delivery rechecks the fixture against current
sides when identity evidence exists. This does not change yellow-card rules.

New archives retain the capture check. The December 23 pre-guard collector
hash is recognized for offline scoring with collector_changed=true. The
scoring modules must still match. The original archive and all 48 differences
remain intact. G4 requires prospective evidence from newly pinned fixtures
and review of the historical discrepancy before disposition.
