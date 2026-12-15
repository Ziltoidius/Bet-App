# P0 remaining checks under v2.3

Use [roadmap v2.3 §§12 and 15](../Football_Analytics_Master_Roadmap_v2.3.md#12-p0-instructions-for-codex)
for the audit boundary. This document lists the evidence needed before
the owner reviews G0. The [progress tracker](../architecture_update_progress.md)
continues to track completed work.

## 1. Evidence available while production is pending

| Question | Verified source or current limit |
| --- | --- |
| What clock and score were saved? | [LiveMatchSample](../../../bet_app/apps/matches/models.py#L197) stores an integer elapsed minute, fixture JSON and local save time. The [collector](../../../bet_app/apps/matches/live_match_monitor.py#L176) copies provider elapsed minutes and keeps raw status in the JSON. Save time is availability evidence for replay. It cannot establish exact match-clock seconds. Audit raw extra/stoppage separately. |
| Can we reconstruct a goal and restart? | The fixture payload can include score and events. The collector may fetch events separately when absent. A score change and an advancing minute leave restart unverified. Look for independently timestamped restart evidence and event corrections. Legacy save times do not reveal each endpoint's first receipt time. |
| Can we identify the pre-match favorite? | [MatchAnalysisSnapshot](../../../bet_app/apps/matches/models.py#L156) retains timestamped corner predictions and baseline evidence. An expected corner count alone cannot identify the match favorite. Verify which actual prematch strength evidence was retained, timestamped and available before kickoff. |
| Can we determine knockout incentives? | Verify leg, aggregate score and applicable competition rules as of the observation. A fixture score alone cannot determine whether a team trails on aggregate. |
| Can we settle first-half statistics? | [MatchTeamStatistics](../../../bet_app/apps/matches/models.py#L73) holds cumulative totals. Use trustworthy explicit half totals or validated halftime observations. Keep corrections visible and leave settlement unknown when half-end evidence is missing. |
| Which odds can we replay? | [LiveCornerMarketSnapshot](../../../bet_app/apps/matches/models.py#L222) has quote status, checked and provider timestamps, and quote JSON. [Legacy capture](../../../bet_app/apps/matches/corner_markets.py#L26) filters by match state and ends at minute 81. Count last usable stats and last usable exact quote separately. An absent row may reflect collection scope rather than bookmaker coverage. |

## 2. Completed full-match file check

Verified fixture IDs and all **241 saved response hashes** across the two
local full-match runs. The December 10 manifest recorded 231 attempts.
Both fixtures reached FT with both sides' corner and yellow-card counts.
Halftime snapshots also contained both sides' counts. Treat the values as
observed provider totals pending a check for corrections and period
semantics.

| Fixture | Capture | Last HT corners / yellows, home–away | FT corners / yellows, home–away |
| --- | --- | --- | --- |
| 1636214 · Europa League | 114 responses, terminal FT | 1–3 / 0–1 | 5–7 / 0–1 |
| 1636394 · Conference League | 117 responses, terminal FT | 2–1 / 0–0 | 5–2 / 1–1 |
| 1563324 · Championship | 10 responses, then a URLError on attempt 11 | Unobserved | Unobserved |

Championship coverage ends in the first half. Preserve this failed
attempt and the missing remainder in the coverage denominator. The stop
label groups poll failures and quota, while the manifest identifies a
URLError for this run.

## 3. Production extract acceptance and follow-up

1. **Check scope and chronology first.** Request a read-only, sanitized
   extract for manually logged fixtures 1570489 and 1570484 plus a
   documented comparison cohort that includes a lower division where
   available. Retain the export time, cutoff, source, query scope and row
   counts. Check whether both fixtures have live rows before promising a
   timing comparison.
2. **Join the evidence by fixture and time.** Include fixture identity,
   competition and season, team mappings, kickoff, terminal status,
   timestamped samples with raw phase/elapsed/extra, score, available
   events, and needed team statistics. Include available timestamped
   prematch evidence, halftime/final totals, and relevant quote or
   alert/outcome records with their revisions where present. Keep secrets,
   account and delivery identifiers outside the extract.
3. **Build the capability matrix.** Use competition, season, period,
   statistic, team or combined scope, market side and bookmaker where
   known. Separate live from prematch. Record observed dates, fixture and
   observation denominators, missing fields, corrections, and last usable
   statistics and quote minutes. Distinguish available, unobserved,
   disabled, and unsupported based on evidence.
4. **Pair manual and stored observations.** Use last unchanged and first
   changed observations with actual timestamps. Preserve ambiguous
   matches, reversals and gaps. Keep relative broadcast timing separate
   from independently verified on-field timing. A market log without
   wall times can support visibility and settlement research.
5. **Complete separate live and host checks.** Repeat the bounded batch
   comparison during changing counters. Measure peak quota and fallback
   overlap, exact-market availability and suspension, target-host
   resource use, and isolated backup restore and Redis recovery.
   Existing local measurements remain a baseline.

## 4. G0 review packet

Bring the dependency map, capability matrix, timing and quota logs, alert
and outcome inventory, evidence gaps and risks, and market/latency
feasibility assessment to the owner. Include an additive migration
option, rollback approach, and P1 acceptance tests for the shared
stateless scenario and frozen-context determinism. Record reviewer,
date and disposition. P1 remains on hold until that review.
