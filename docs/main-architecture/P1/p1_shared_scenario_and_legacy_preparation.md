# P1 shared scenario and legacy preparation

Implementation follows the [v2.3 P1 boundary](../Football_Analytics_Master_Roadmap_v2.3.md#p1--frozen-implementation-boundary)
and [catalogue review](p1_shared_strategy_catalogue_review.md).

## Contracts and adapters

The [scenario evaluator](../../../bet_app/apps/matches/scenario_evaluation.py)
accepts a frozen as-of context derived from an accepted replay row.
Nested observations and rolling features are copied into immutable
mappings and tuples. Favorite evidence supplies fixture identity,
classification, optional team ID, source, revision, evidence ID and
availability. TEAM requires a valid team ID. NONE is a verified
classification with no favorite; UNKNOWN is unresolved evidence.
An eligible known classification must precede kickoff and be
available by the evaluated observation.

TRAILING_FAVORITE compares the subject's goals to the opposing team.
It returns TRUE for a trailing favorite, FALSE for a known
non-favorite or a favorite that is level or ahead, and UNKNOWN when
required evidence is missing or known stale. The synthetic goal and
corner consumers share one immutable evaluation with its observation,
subject, definition revision, parameter hash and favorite evidence.
The three synthetic decisions are MATCHED, REJECTED and SKIPPED.
There are no probability or market targets in these consumers.

The normalized metric map now includes `fouls` and `blocked_shots`.
Existing normalized records that predate these fields remain usable;
the new metric endpoints are missing when absent. The
[legacy adapter](../../../bet_app/apps/matches/legacy_observation_normalization.py)
uses legacy persistence time as availability, preserving the saved
sample ID. Request and provider observation times remain unknown.
The adapter supports saved fixture detail with team statistics and
the grouped sanitized export used in P0. Final totals are excluded
from as-of observations. Use an approved, unexpired export:

```sh
.venv/bin/python -m scripts.normalize_p1_observations \
  /path/to/legacy-export.json --legacy-export --run-id legacy-export |
  .venv/bin/python -m scripts.replay_p1_observations
```

## Exploratory catalogue checks on real saved observations

Read-only replay of the restored December 23 snapshot for manual event
fixtures 1636237 (73 samples), 1654580 (63), 1570489 (73), and 1570484
(65) accepted all 274 observations. Reversed input order produced
identical output. There were 148 exact same-half ten-minute windows,
equivalent to 296 team-window opportunities.

| Evidence or catalogue threshold | Eligible | Meets threshold |
| --- | ---: | ---: |
| S02 VOLUME_10, at least four team shots | 288 team-windows | 16 |
| S03 VOLUME, at least two shots each and six combined | 142 paired windows | 10 |
| S03 THREAT, on target or inside box for each side, conditional on volume | 10 paired qualifying windows | 10 |
| S05 four or more fouls | 252 team-windows | 0 |
| Blocked shots delta available | 244 of 296 team-windows | — |

These are exploratory observed-window counts, applying the catalogue's
demo thresholds. They are not independent forecasts, scored future
outcomes or claims of effectiveness. S02 spread and S04 adjacent
window comparisons need additional explicitly identified subwindows.
S05 referee and S06 urgency research remain separate. Real favorite
classification has not been established in these observations, so
the shared scenario is validated using synthetic inputs.

## Existing strategy integration preparation

- Corner v1 and v2 remain comparison sources for saved team forecasts.
  Their existing comparison selects a same-row forecast near minute
  60 and a fixed five-corner outcome. For P4, pair legacy and new
  versions on identical normalized inputs, exact frozen target,
  evaluation time and final regulation counts.
- Corner v3 uses stored corner-market snapshots, exact over lines and
  its existing quote checks. Retain quote and delivery provenance
  alongside the observation for parity. Bookmaker identity and
  settlement period remain limitations of the retained source.
- Yellow-card Legacy, V2, V3 and Dual replay use historical totals and
  regime-specific gating. Preserve exact baseline evidence and time
  cutoffs. Compare only shared observation and target pairs for
  accuracy, with eligibility and misses reported independently.

These are integration boundaries for the registered legacy strategies
under P4. The pure P1 context can support their future adapters.
P2 introduces benchmark and probability contracts; P3 introduces
stateful policy and opportunities. Existing production ownership and
delivery remain governed by the roadmap.

## Verification and disposition

Eighteen focused tests passed in the isolated SQLite test environment
with migrations disabled, including ten new acceptance cases plus the
existing corner comparison and yellow-card regime tests. Verified
favorite states, absent and late evidence, away favorite, shared
result identity, duplicate and late observations, current-minute
correction, fixed-context purity and nested immutability, new metric
windows and earlier schema compatibility. Ruff passed. No provider
calls or live integration were needed.

Offline P1 preparation is complete for the requested scope. Record
formal G1 review separately, and carry the live feasibility and
legacy parity measurements to the applicable later gates.
