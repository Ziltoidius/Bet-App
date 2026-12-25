# P1 synthetic shared-scenario test draft

This draft exercises the [v2.3 shared scenario and purity requirements](../Football_Analytics_Master_Roadmap_v2.3.md#3a-shared-scenarios-are-a-p1-deliverable).
Use the existing [normalizer](p1_observation_normalization.md) and
[replay](p1_deterministic_replay.md) for the input boundary. The scenario
evaluator and its two test consumers are the code this test will drive.

## 1. Replay a shared trailing-favorite scenario

Use a synthetic fixture with team A at home and team B away. Freeze team A
as the pre-match favorite with an evidence ID and availability timestamp
before kickoff. Supply fixture-detail captures with fixed UTC availability
times, integer match minutes and stable capture IDs. Score is home–away.

| Capture | Saved match minute | Score | Expected scenario |
| --- | ---: | --- | --- |
| 1 | 54 | 0–0 | FALSE |
| 2 | 56 | 0–1 | TRUE |
| 3 | 58 | 0–1 | TRUE |
| 4 | 60 | 1–1 | FALSE |

Normalize and replay the captures. Evaluate `TRAILING_FAVORITE` once per
accepted snapshot, favorite team and definition revision. Give a goal
consumer and a corner consumer the same immutable result. Assert both
reference the same evaluation identity, including fixture, observation,
subject and definition revision. Assert the exact sequence above.
The consumers exercise shared input and skip behavior. They need no
probability, market price, delivery or transition tracking.

## 2. Test the evidence boundaries

| Variation | Expected result |
| --- | --- |
| Favorite evidence absent or only becomes available after the evaluated observation | UNKNOWN with an evidence reason. Both dependent consumers skip. |
| One side's score is missing | UNKNOWN with a score reason. A reported 0 remains valid. |
| Duplicate capture 2 with identical source and content | One accepted observation and one shared evaluation for capture 2. |
| A new 54′ observation arrives after the 56′ capture | The replay retains it as late evidence. It does not replace the accepted 56′ score or generate a new current evaluation. |
| Late correction arrives at the current sporting minute with a distinct observation ID and a corrected score | A new evaluation reflects the corrected score from that availability time. The earlier evaluation keeps its original result and evidence. |
| No exact 5-minute anchor within the same half | The replay reports a missing window. The score-only scenario still evaluates when its own required inputs are present. A pressure-dependent rule has insufficient window evidence. |

For the correction case, use a separate variant where a 56′ capture first
shows 0–1 and a later 56′ capture corrects it to 0–0. Assert TRUE for the
first evaluation and FALSE for the correction. No entry or exit counting
is part of this P1 test.

## 3. Prove fixed-context purity

Build a frozen first-half 36′ context with score 0–1, the known favorite,
and a five-minute window anchored to 31′. Include the fixture and
observation IDs, fixed evaluation time, features, quality and definition
revision. Build a separate 34′ context.

1. Evaluate the frozen 36′ context by itself.
2. Evaluate 34′ and then pass the identical frozen 36′ context again.
3. Compare canonical 36′ outputs, excluding execution metadata. Assert
   that both inputs remain equal to their original values.
4. Feed equivalent frozen inputs through the direct evaluator and replay
   adapters. Their evaluation identities, evidence references, reasons,
   and consumer decisions must agree.

The 36′ window is part of the frozen input for both runs. Rebuilding it
from a standalone 36′ observation would change the test input. Use fixed
clocks and local synthetic fixtures. No live provider, database, market,
or delivery access is needed.

## 4. Catalogue v0.2 additions

The [catalogue review](p1_shared_strategy_catalogue_review.md) adds
explicit favorite states UNKNOWN, NONE and TEAM. Test a verified
NONE and a known different favorite returning FALSE, an away favorite
using its own score, a classification acquired after kickoff returning
UNKNOWN, and a known stale score returning UNKNOWN for the favorite.
Reject an inconsistent fixture or team ID. Verify that mutation of the
original nested input dictionaries cannot affect a frozen context.
