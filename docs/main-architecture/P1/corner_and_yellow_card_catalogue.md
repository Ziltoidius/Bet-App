# Corner and yellow-card strategy plan v0.1

Proposed offline experiments from [catalogue v0.2, experiment A](../outside-input/Shared_Strategy_Catalogue_v0.2.md#4-cross-market-experiments-after-p1).
The admin demo currently exercises S01 alone. These thresholds are research
inputs. Implementation follows G2 review and the [v2.3 roadmap](../Football_Analytics_Master_Roadmap_v2.3.md).

## Shared decision at minute t

1. Pin fixture, period, team IDs, observation availability, source IDs,
   parameter hash and rule revisions. Require verified pre-kickoff favorite
   A, opponent B, and A trailing by exactly one goal (S01 plus score gap).
   Exclude manual demo assumptions from benchmarking.
2. Require ten regulation minutes of same-half history and ten remaining.
   Use a two-minute safety margin for minute precision, latest anchors
   33′ and 78′. Skip ambiguous clocks, stale counts and counter reversals.
3. Compare S02 VOLUME_10 (at least four A shots in ten minutes) with
   SPREAD_10 (also at least one in each of (t−10,t−6] and (t−4,t]).
   Record exact boundary IDs and freshness. Missing interior boundaries
   can leave spread unknown while volume remains usable.
4. Evaluate the two consumers independently using SPREAD_10. Record
   MATCHED, REJECTED or SKIPPED with reasons for each observation.
   Missing shared evidence skips both. Missing market evidence affects
   only the dependent consumer. Keep S05 retired as a shared rule.

| Proposed ID | Additional ten-minute delta | Outcome in (t,t+10] |
| --- | --- | --- |
| CORNER_EQUALIZER v1 | A has at least two blocked shots | A wins at least one corner |
| YELLOW_DEFENDING v1 | B commits at least four fouls | B receives at least one qualifying yellow |

## Implementation and acceptance

1. Audit blocked shots, team fouls, yellow cards and corner counters by
   stable provider team ID. Reconcile yellow events with the existing
   team statistics. Freeze second-yellow, bench and rescinded-card handling
   before grading. Censor unresolved outcomes.
2. Build replay-only tests. At 66′ with A trailing 0–1, use cumulative
   A shots 0,1,1,2,3,4 at two-minute intervals from 56′, three blocked shots
   and four B fouls. Both match. Three fouls reject only cards. Missing
   B fouls skip only cards. One blocked shot rejects only corners.
   Shots 0,0,0,0,0,4 pass volume alone. Test reversed sides and an 83′ skip.
3. Add separate dashboard columns with subject, version, supporting deltas
   and skip reason. Replay the same fixtures twice and compare decisions.
4. Export eligible non-alerts and matches. Grade each market independently
   with verified outcome coverage. Separate censoring from misses. Compare
   volume and spread on common observations, report coverage by league
   and minute, and cluster uncertainty by fixture. Review against existing
   corner and yellow-card behavior before any live integration.
