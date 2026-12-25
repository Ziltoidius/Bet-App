# P1 deterministic replay and rolling windows

The [offline replay command](../../../scripts/replay_p1_observations.py)
reads the JSON Lines produced by
[fixture observation normalization](p1_observation_normalization.md).
It applies the [replay and window functions](../../../bet_app/apps/matches/observation_replay.py)
without provider, database or notification access.

```sh
.venv/bin/python -B -m scripts.normalize_p1_observations \
  /Users/ziltoidian/Dev/Projects/Bet_P05/full-match-2026-12-10 \
  --run-id full-match-2026-12-10 |
  .venv/bin/python -B -m scripts.replay_p1_observations
```

## Ordering and as-of history

Order by recorded availability and break ties by run ID and capture ID.
A failed attempt stays visible at its request start and contributes no
statistics. Suppress exact duplicates by capture identity and reject
conflicting rows with that identity. Separate distinct polls even when
their payloads are identical. History is local to each fixture and to
each replay invocation. Preserve a late match-clock row in the trace
without replacing accepted history or changing an earlier result.

## Rolling windows

For each accepted observation, attempt 5-, 10-, 15- and 30-minute windows.
Use the latest prior accepted observation at the exact target integer
minute in the same half. These are minute-resolution deltas. The replay
does not interpolate, infer exact seconds, or earn a valid anchor by
crossing halftime. Regulation windows require absolute elapsed within
0–45 for the first half or 45–90 for the second. An out-of-range clock
stays in the trace with INELIGIBLE_MATCH_CLOCK and does not advance
accepted history. Known stoppage (nonzero extra) remains visible with
ineligible windows. Extra time and shootouts are out of regulation.
Failure to find an eligible anchor produces an explicit window status.

Each anchored window includes both observation IDs and separate home
and away deltas. A missing endpoint yields an unavailable metric.
A decrease at any reported sample after the anchor invalidates that
metric for the window, even if it later rebounds. Missing intermediate
values supply no evidence about unobserved changes. Zero remains a valid
delta. Decimal xG deltas are serialized as strings. An anchored window
does not imply that every metric was available.

## Verification

The December 10 capture replayed 231 observations and produced 156, 135,
114 and 55 anchored windows for 5, 10, 15 and 30 minutes respectively.
The shortened December 11 run replayed ten observations and one gap.
That run had no eligible rolling window. Reversing input order produced
the same traces. Synthetic checks covered duplicate suppression,
conflicting identities, late observations, corrections, missing metrics,
decimal xG, halftime, stoppage and earlier decisions remaining unchanged
when later data arrives.

Shared scenario and strategy evaluation remain separate P1 work.
