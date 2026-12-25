# Shared strategy catalogue review for P1

Reviewed [Shared Strategy Catalogue v0.2](../outside-input/Shared_Strategy_Catalogue_v0.2.md)
against [roadmap v2.3](../Football_Analytics_Master_Roadmap_v2.3.md#p1--frozen-implementation-boundary)
and the implemented normalization and replay functions. The catalogue
fits the current offline P1 scope. Its tactical candidates remain
research proposals with demo thresholds.

## Contract decisions for S01

- Define favorite evidence explicitly as UNKNOWN, NONE or TEAM with a
  stable provider team ID for TEAM. Preserve its fixture key, source,
  revision and availability before kickoff. Evidence obtained after
  kickoff cannot establish a pre-match classification for this test.
- Build a frozen base context using normalized observation identity,
  availability, period, team IDs, score, quality and rolling features.
  Freeze nested values as well as the outer object. Test that changing
  the source dictionaries after building the context cannot change it.
- Evaluate TRAILING_FAVORITE per subject. Verified NONE or a different
  favorite determines FALSE. Unknown favorite evidence or unusable score
  for a known favorite determines UNKNOWN. Reject inconsistent fixture
  or team IDs. Mark score freshness as unknown unless supported by the
  source. A known stale score cannot establish a trailing condition.
- Freeze an evaluation identity using the observation, subject and
  definition revision, with parameter hash and evidence references.
  One result feeds the goal and corner test consumers. TRUE maps to
  MATCHED, FALSE to REJECTED and UNKNOWN to SKIPPED for the synthetic
  consumers. These are acceptance labels, not market hypotheses.
- Preserve the existing 54–60 minute acceptance sequence and 36-minute
  fixed-context purity case. Add verified no favorite, known different
  favorite, away favorite, evidence acquired after kickoff, stale score,
  and mutation of original inputs.

## Fit with the existing implementation

| Catalogue proposal | Existing contract | Follow-up |
| --- | --- | --- |
| S02 volume and spread | Replay already produces exact same-half 10-minute deltas. Five-minute anchors can be sparse on two-minute polling. Windows carry actual observation IDs and minute precision. | Compare volume and spread in later research. Extra subintervals need explicit boundary IDs. Distinct capture identity alone does not establish fresh evidence. |
| S03 bilateral pressure | The normalizer includes total shots, shots on target and inside-box shots. | Later compare volume versus threat on the same observations. Keep overlapping shot categories separate. |
| S04 offensive deceleration | One window per duration is emitted at each observation. | Adjacent-window features need explicit start/end identity and coverage. Defer per catalogue. |
| S05 foul intensity | Fouls are absent from the current normalized metric map. | Add fouls and verified team attribution when the card feature needs them. Preserve the historical scenario ID. |
| S06 late close game | Regulation phase and score are already present. Unknown red counts remain null. | Keep this as a reporting stratum pending evidence of cross-market reuse. |

Blocked shots are also absent from the current normalized map, though
the P0 coverage matrix established recorded both-team blocked-shot
values in 25,382 of 30,695 samples. A later feature can map that field
with the same quality semantics. Avoid expanding S01 over unrelated
metrics. The current replay uses exact integer-minute anchors. Its
available deltas describe observed counter changes, with freshness
and interval precision explicitly limited by the source.

The ten-minute outcome labels, period remaining, and censored outcome
requirements belong to later benchmarking. The post-goal six-minute
confirmation experiment requires independently verified restart and
pre-goal comparator evidence. The P0 market audit found no verified
bookmaker-specific first-half team-under quote series. Preserve the
experiment for research subject to those gates.

## Integration decision

Use the catalogue as input to the S01 contract and synthetic tests.
The upcoming implementation remains the pure shared scenario and
synthetic consumers under v2.3. Keep S02–S06 and extra window lengths
for later evidence and phase review. No application code was changed
during this document review.
