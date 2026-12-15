# Football Analytics Platform — Master Architecture Roadmap

**Revision 2.3 · Post-review draft · P1 scope frozen for planning**

## Review in five minutes

**Revision priority.** §15 governs the scope and safety decisions amended after the v2.2 review. Sections 3–14 describe the full destination architecture. This document does not certify audit completion or grant execution permissions.

**Recommended sequence.** Prioritize shared tactical scenarios in P0 and P1. Authorize only the bounded read-only P0 audit under the existing plan. Review P0 findings before implementing P1. No live activation, migration or quota change follows from this draft.

| Read first | What changed | What stays deferred |
|---|---|---|
| §3A | One versioned scenario result shared by goals, corners and cards | Full tactical catalogue and configuration editor |
| §10 | Synthetic cross-market test in P1, before live strategy work | Production policy execution and operational replay |
| §12 | Audit whether stored observations can reconstruct scenarios | Historical analysis commands and new data capture |
| §13 | Explicit policy, conflict and notification rules with a first-half example | Activation of experimental corner alerts |
| §14–15 | Evidence requirements, test cases and implementation gates | Model promotion |

This consolidated draft carries forward the governing v2 design and integrates the v2.1 alert policies and the relevant historical analysis v0.2 constraints. It replaces their implementation sequencing for this proposal. The original v2 appendices remain archived separately. Existing repository behavior, available fields and model accuracy require verification.

## 1. Product objectives and boundaries

Monitor configured top-five European leagues (Premier League, La Liga, Serie A, Bundesliga, Ligue 1), collect historical and live football statistics, detect contextual goal, corner and yellow-card opportunities, and deliver timely Telegram notifications. Preserve existing active corner/card alerts throughout migration. Goals are the first native implementation of shared analytics; predictive candidate tracking is a cross-market extension. Optimize useful lead time, not merely Python execution time. A statistical signal, probability, available bookmaker market and executable value are distinct. Manual interaction only; no automated wagers. API-Football first; second provider conditional on measured limitations and budget. No external AI inference in the live hot path.

## 2. Architecture and patterns

```mermaid
flowchart TD
  A[API-Football adapter] --> B[Quota-aware centralized collector]
  B --> C[Durable normalized snapshots and events]
  C --> D[Shared feature builder and quality checks]
  D --> X[Shared scenario evaluation]
  X --> E[Immutable evaluation context]
  R[Replay ordered by availability] --> D
  E --> F[Goal strategies and models]
  E --> G[Corner strategies and models]
  E --> H[Card strategies and models]
  F --> I[Candidates and alert policies]
  G --> I
  H --> I

  C --> R
  C --> N[Settlement and benchmarks]
  I --> Q{Eligible live owner?}
  Q -->|Yes| J[Atomic signal and notification outbox]
  J --> K[Claim and revalidate]
  K --> L[Telegram market topics]
  Q -->|No| V[Isolated evaluation results]
```

Modular Django monolith; PostgreSQL durable truth; Redis optional bounded cache and Celery broker as appropriate; Celery thin orchestration; Docker Compose initially; Traefik only if public endpoints needed. Strategy + Registry for versioned pure rules; Adapter for providers and legacy logic; Pipeline for feature computation; Strangler Fig for gradual migration; Specification for composable conditions; State Machine and optimistic concurrency for candidates; domain events for immediate post-commit processing; transactional outbox for notifications. Avoid Kafka, Kubernetes, microservices and mandatory file moves until measured need. Separate market probability models; share math, not unvalidated coefficients. No strategy directly calls provider, sends messages, schedules tasks or mutates snapshots. Build only required features; use one collection and feature computation per fixture observation.

Suggested logical modules: `football`, `providers/api_football`, `monitoring`, `analytics/core`, `analytics/features`, `analytics/scenarios`, `analytics/probability`, `analytics/{goals,corners,cards}`, `opportunities`, `signals`, `notifications`, `validation`. Actual repository boundaries and existing IDs take precedence.

## 3. Contract map across phases

P1 implements only the subset in §15. Later records describe integration boundaries.

| Entity | Required semantics |
|---|---|
| Fixture / MatchEvent | Canonical IDs, provider mapping, status, score, event time if trustworthy, correction history |
| LiveSnapshot | Immutable observation ID, fixture, source, received/observed UTC, nullable source timestamp, sequence, period, elapsed, extra, period-relative clock, cumulative match clock, score, team counters, metric quality |
| FeatureSet / EvaluationContext | Snapshot reference, as-of historical inputs, rolling windows, context, quality, feature version; read-only |
| StrategyEvaluation | Strategy ID/version/config hash, snapshot, MATCHED/REJECTED/SKIPPED, reason codes, evidence, pending conditions |
| MarketPrediction | Model/version, snapshot, as-of time, market type/period/side/team, frozen decimal line (nullable BTTS), score, probability nullable |
| Opportunity | Candidate identity, state/version, last processed sequence, frozen market, confirmation policy, timestamps, expiry, invalidation reason |
| Signal | Evaluation/prediction references, eligibility, expiry, supersession, independent settlement |
| Outbox / DeliveryAttempt | Destination, dedup key, status, claim token, lease, attempts, retry time, expiry, external message ID if returned |
| BenchmarkEvaluation | Fixture, period-relative slot, actual snapshot, model/version, quality, status, normalized prediction references |

Store provider raw timing separately from derived clocks. Match-clock seconds exclude halftime but are not actual ball-in-play time. Initial windows are same-period only: no halftime bridging. Account for stoppage time and unknown extra minutes; do not fabricate second-level precision from integer minutes. Use 5/10/15/30-minute deltas with explicit coverage and boundary tolerance; incomplete or corrected counters are not zero. Preserve original observations and later corrections, reject stale live-state updates, use deterministic per-fixture sequencing with source ordering where trustworthy. Audit provider timestamp semantics; unchanged counters do not prove stale data, successful HTTP does not prove freshness. Distinguish missing, unknown, stale, fresh and corrected (quality dimensions may be separate). Record shots, SOT, inside-box shots, corners, fouls, cards, score, red cards and optional xG per team. Shared features: pressure, discipline, match context, historical baselines, team strength. Avoid double counting correlated features. Cache historical features as-of kickoff/version.

## 3A. Shared scenarios are a P1 deliverable

**Ownership.** Features measure what changed. A scenario describes a tactical condition for a team or fixture. A strategy interprets it for a market. A model estimates the target probability. An alert policy determines eligibility and message intent. The opportunity component alone owns pending confirmations, cooldowns and expiry. Keep the existing registry infrastructure with typed definitions. No extra service, worker, poll or standalone scenario state machine.

**Evaluation order.** Build a read-only base context from the snapshot, eligible as-of history, quality and clock. Evaluate each required scenario once per subject and version. Attach the immutable result map to the final context before running strategies. Scenario definitions cannot depend on strategies, prices, alerts or later outcomes. Existing strategies may use features directly. Reject circular dependencies and unresolved versions at configuration load.

| Record | Minimum contract |
|---|---|
| ScenarioDefinition | Stable ID, version, parameter hash, required features and quality, subject resolution, period scope, expiry or gap rule |
| ScenarioEvaluation | Fixture, observation sequence, subject ID, definition identity, as-of time, period, TRUE / FALSE / UNKNOWN, evidence references, reasons and optional measured intensity with units |
| ScenarioTransition (P3, opportunities only) | Prior and current evaluation IDs, observed change, first known time, source event reference if verified, correction link if relevant |
| StrategyEvaluation extension | Exact scenario references, frozen feature and strategy versions, reason for skip or fallback |
| PolicyDecision | Policy revision, candidate revision, all contributors, resolved market, model and quote references where available, action, vetoes, conflict result and mode |

These are logical records. P1 needs no dedicated table per type. Batch audit records and benchmark storage costs before choosing persistence. Use fixture, period, subject, definition revision and observation identity for deduplication, isolated by run. Resolve favorites from frozen pre-match evidence. Never infer strength from the final result.

**P3 continuity rules (opportunities only).** Multiple scenarios may be true together. Derive transitions from ordered evidence. UNKNOWN blocks dependent confirmation and breaks consecutive evidence. It does not prove a tactical reversal. Record reacquisition after a gap without inventing onset or treating it as a new goal. Reset period-scoped evidence at halftime. No transition across definition revisions. Corrections append evidence and invalidate affected pending candidates without rewriting previously sent decisions. The observed transition time is the first known time, not necessarily the event time.

**P1 acceptance slice.** Use a synthetic pre-match favorite A, level at 54′, trailing at 56′, still trailing at 58′ and level again at 60′. Two test consumers for goals and corners must reference the same TRAILING_FAVORITE evaluation per snapshot. P1 asserts FALSE, TRUE, TRUE, FALSE in order. Only P3 derives one entry and one exit. Simulate a missing favorite, duplicate 56′ poll, late 54′ poll and correction. Unknown strength skips both dependent rules. Verify duplicate suppression and ordering at the snapshot boundary and identical live-style versus replay decision traces with clocks and inputs fixed. No provider, Telegram, database migration or market model required. Keep pressure as a separate predicate so score alone never implies attacking dominance.

## 4. Ingestion, latency and resource budgets

Bulk fixture discovery and centralized detailed stats; verify whether events endpoint is additionally required. Preserve current coverage until parity established. Initial illustrative detailed polling: 0–15 min every 3–5 min, 15–30 every 2 min, later 60–90s, priority 60s; armed experiments 20–30s only if freshness/quota measurements justify. Bulk discovery ~60s candidate, not fixed. Pause halftime except needed reconciliation; bounded final reconciliation. Reserve quota for retries/finals, enforce daily and minute limits, jitter/backoff, timeouts, bounded concurrency and per-fixture single-flight. No independent market polling. Priority hints must not starve ordinary fixtures; record coverage and polling-policy version. Faster polling cannot remove provider publication lag. Audit data licensing and retention.

Hot path: receive → normalize/persist → immediately evaluate cached features and strategies → batch audit writes → atomically commit eligible signal/outbox → dispatch. Cold path: historical sync, aggregation, settlement, calibration, reports, training. Four logical queues: `live_ingestion`, `live_analytics`, `notifications`, `cold_analytics`; physical pools determined by measured capacity. Reserve notification capacity; avoid cold work contending for DB/CPU. No minute-scale independent schedules between live stages. Immediate post-commit dispatch plus recovery sweeper. Redis reconstructible from PostgreSQL. Keep audit records for matched/rejected/skipped evaluations, batch writes rather than per-rule transactions; load-test synchronous persistence and preserve replay inputs.

Proposed p95 receipt-to-Telegram-API-acceptance <=3s, p99 <=8s stretch guardrail; diagnostic p95 budgets: normalization 200ms, features 300ms, strategy batch 200ms, signal/outbox 200ms, queue 500ms, Telegram 1500ms. Component percentiles do not sum to end-to-end percentiles. Record request start/end, observation, normalization, queue/start, features, evaluation, commit, send start, acceptance, optional manual receipt/open/market observation. Monotonic local timers and synchronized UTC across processes. Measure provider lag only with trustworthy occurrence/source times; otherwise report unknown and endpoint synchronization differences. Track p50/p95/p99, errors, expired signals, quota, freshness, queue age and peak load. Telegram acceptance is not phone receipt. Provider latency and market availability may dominate all internal improvements.

## 5. Concurrency, notification safety and settlement

Atomically claim PENDING outbox rows using PostgreSQL `SELECT FOR UPDATE SKIP LOCKED`, set SENDING, claim token and bounded lease, commit before HTTP. Immediate dispatcher and sweeper use same claim path. HTTP timeout must fit lease and remaining TTL; old workers cannot finalize newer claims. Recover pre-send crashes; ambiguous post-send failures enter UNCERTAIN with explicit bounded retry policy, not automatic exactly-once claims. No stale retries. Configurable minimum remaining dispatch TTL (initial 5s hypothesis); separate candidate TTL, signal TTL and human usability window. Respect Telegram rate limits and retry-after; verify chat/group/bot limits, do not assume topics independent. Shadow persists isolated evidence only. No Telegram, live outbox or live suppression from shadow runs.

Immediately before send read latest authoritative fixture/snapshot version, check freshness, status, expiry and market-specific relevance. Revalidate if score, cards, target counter or context changes; suppress if already settled, invalidated, expired or unavailable evidence. Do not universally invalidate all markets for every goal/red card; use market-aware service. No external call inside DB transaction. A residual race between check and HTTP remains unavoidable. Record invalidation reason/time and supersession; never erase original prediction. Dedup by fixture, market type, period, side, frozen line, team and destination; consolidate overlapping strategies while retaining individual evaluations. Cooldowns and update policies versioned. One active notification owner per market during migration.

Independent lifecycles: opportunity CANDIDATE → ARMED → CONFIRMED (or EXPIRED/INVALIDATED); delivery PENDING → SENDING → SENT (or FAILED/UNCERTAIN/EXPIRED); settlement PENDING → WON/LOST/VOID/UNRESOLVED. A delivery failure does not erase statistical outcome. Freeze target line at decision time; never shift it silently after a goal. Half-point lines only initially; BTTS has no numeric line. Regulation including stoppage; first-half settlement at HT; no extra time. Verify actual bookmaker card counting and void rules before economic analysis.

## 6. Goal probability engine (P2)

Pre-match expected home and away goals from historical 5/10/20 matches, home/away, attack/defense, league baseline, xG where available, shrink small samples; H2H supplementary. Fit using information available before kickoff. Model A linear remaining exposure baseline; Model B empirical remaining scoring share by period/time, then fitted score/red-card context; Model C adds recent live pressure. Keep A as comparator; no arbitrary independent multipliers presented as calibrated. Late tied matches do not universally suppress scoring. Red-card effects asymmetric and context-dependent. Estimate stoppage from historical evidence, not fixed universal values.

For current count C and half-line L, remaining goals N ~ Poisson(lambda_remaining) baseline: P(over L)=1−F(floor(L)−C); P(under L)=F(floor(L)−C); P(at least one)=1−exp(−lambda_remaining). F(k<0)=0. Additional goal = over C+0.5; under C+0.5 = no more goals; under C+1.5 = at most one more. No signals for settled lines. Team-specific and joint BTTS models later; if one team has scored BTTS depends on scoreless team; if neither has scored joint distribution required; both scored settled. Test alternatives (negative binomial, time-varying hazard) against baselines. No cumulative xG-minus-goals requirement: missed chances do not guarantee future conversion.

## 7. Strategy catalogue (P3–P5)

All thresholds below are unvalidated hypotheses, configurable/versioned. Minutes are conventional displayed match minutes; rolling windows same-period and valid. Missing required features cause SKIPPED or explicitly versioned fallback, never zero. Fresh xG optional; audit inside-box coverage. Keep original hypotheses in appendices for comparison, not simultaneous mandatory rules.

| Strategy | Version | Proposed initial conditions and target |
|---|---|---|
| GOAL_OVER_01 | 1.0 | 35–82; last10 shots >=4, SOT >=2, box shots >=2; fresh xG >=0.30 or if unavailable SOT >=3; total reds <=1; FT over C+0.5 |
| GOAL_UNDER_01 | 1.0 | 58–80; last15 SOT <=1, box shots <=1; prematch lambda <=2.60; no reds; compare tied-only vs general variant; FT under C+0.5 and separately C+1.5 |
| GOAL_OVER_FH | 1.1 | 22–38 first half; last10 shots >=5, SOT >=2, box >=3; prematch total >=2.80; 1H over C+0.5; needs first-half probability model |
| GOAL_OVER_02 | 1.1 | 60–85; trailing by one, home or stronger prematch scoring expectation; trailing last10 box >=2, corners >=2, no trailing red; FT over C+0.5; compare original shot-based variant |
| GOAL_OVER_RC | 1.1 | 46–78; leading/tied team red in last10; advantaged team last5 shots >=2 or box >=1; FT over C+0.5; validate event timing and numerical advantage |
| GOAL_OVER_03 | 1.1 | 25–80; score diff <=1; last15 shots >=6, SOT >=3, each team >=1 shot; optional fresh xG >=0.50 as separate variant; FT over C+0.5 |
| GOAL_UNDER_02 | 1.1 | 60–82; last15 shots <=3, SOT <=1, declining vs prior nonoverlapping 15m; optional fresh xG <=0.15; explicit score context; FT under frozen line |
| GOAL_UNDER_03 | 1.2 | 65–82; lead >=2; each team <=1 shot last15; optional fresh xG <=0.15; test counterattack risk; FT under frozen line |
| GOAL_BTTS_01 | 1.2 | 50–80; 1–0 or 0–1; scoreless team last15 SOT >=2, box >=2; prematch team lambda >=1.10; BTTS yes; other score states separate research |
| GOAL_TEAM_OVER/UNDER | 1.2 | Team-specific remaining scoring distribution and explicit team line; thresholds deferred |

Corner upgrades: preserve existing rules, add rolling corner rates, blocked shots, box pressure, trailing-team context, historical for/against baselines. Card upgrades: preserve existing high-fouls/low-cards logic, add rolling foul intensity, referee profile, team discipline, score/time context; low card count does not imply cards are due. Independent probability models and validation. Rule match is not probability or value. Exact legacy rules unknown until P0.

## 8. Predictive Opportunity Engine (cross-market extension)

Computational anticipation prepares analytical state before confirmation; statistical anticipation tests whether earlier evidence is predictive. Neither bypasses provider lag. Candidate detection uses versioned near-threshold conditions, structured satisfied/pending conditions, immutable early prediction, frozen line, expiry and quality. Armed state caches only useful features and evidence; render final message from latest validated data. On new snapshot reevaluate pending conditions and market relevance, confirm atomically, then normal signal/outbox path. No automatic send merely because an event arrives. Confirmation of a strategy is not confirmation of the predicted outcome; if the outcome already occurred, suppress stale delivery. Use per-fixture bounded candidate counts, priority budgets and cooldowns. Reject older observations via atomic compare-and-set state version and last processed sequence; duplicate events idempotent. Preserve expired/unconfirmed candidates and all state transitions for research.

Three modes: reactive (existing), prepared-confirmed (same rule with precomputation), early prediction (shadow only initially). Example goal: 59' four shots/one SOT/three box shots, candidate; 61' six shots/three SOT/four box shots, fallback confirmation if xG unavailable. Example corners: 63', six corners, five shots/three blocked/four box in last10, candidate over 8.5; example cards: 58', 19 fouls/one yellow, six fouls last10, referee historical 4.8 cards, candidate over 2.5. These are simulated, not validated picks. Preserve early and confirmed predictions separately on same frozen line; do not compare only confirmed subset. Record candidate confirmation/expiry rates, false candidates, missed eligible patterns, lead-time distribution, processing savings, Brier/log loss, outcomes, market availability and price changes. Distinguish time gained by early decision from time saved after confirmation. Evaluate same observation stream first; adaptive polling changes inputs and must be separately tested with coverage controls.

PE v0.1 contracts/persistence/state machine; v0.2 candidate detection; v0.3 prepared confirmation; v0.4 quota-aware priority polling; v0.5 early vs confirmed experiments; v1.0 controlled promotion only after validation; v2.0 learned trajectory/hazard models. Define candidate contracts and implement shadow candidates P3, confirmation P4, adaptive polling P5, validation P6. Do not block base engine on predictive complexity.

## 9. Benchmarks, evaluation and promotion

Every five conventional match minutes (10,15,…,85), bind first valid same-period observation at/after slot within 120s tolerance; persist MISSED if none. Use period-relative time (60' = 15 minutes into second half), not cumulative clock shifted by first-half stoppage. Define first by observation availability/order, not later corrected timestamps; never replace a slot with hindsight. Store actual time, offset, quality and model version. Benchmark all monitored fixtures, including non-triggered and missed slots; normalized market predictions, not hardcoded probability columns. Track monitored vs eligible vs missed coverage; adaptive selection can bias results.

Chronological fixture-grouped splits, walk-forward, untouched holdout; no final stats or later corrections as live features. Compare models A/B/C, legacy/new, early/confirmed using same lines and as-of inputs. Brier, log loss, calibration, coverage, hit rate, uncertainty clustered by fixture, alert volume, latency, market availability. 400 fixtures is a collection target, not a proof of accuracy: 48 fixtures per full round assuming current 20/18-team formats, roughly nine rounds if all monitored. Initial two-round technical pilot; 50 independent signals exploratory, 200–400 stronger target, not guaranteed significance. Develop additional strategies in shadow while collecting; promotion requires predefined out-of-sample and operational gates. Do not tune on final holdout. Odds research separate: timestamped bookmaker/line/price/availability/rules; decimal break-even 1/O and expected unit return pO−1 for simple win/loss; margin, execution delay and suspension matter. No profitability claims without executable evidence.

## 10. Migration and release plan

| Phase | Scope | Exit gate |
|---|---|---|
| P0 / goal 0.0 | Read-only repository, scenario evidence, provider, hardware, latency and concurrency audit | Reviewed findings, bounded diagnostics, additive migration and rollback plan |
| P1 / goal 0.1 | Shared inputs and stateless scenario and strategy evaluation, clock, snapshots, features, ordering, quality, concurrency design | §3A cross-market test plus unit/replay tests incl HT, stoppage, missingness, corrections, duplicate/out-of-order observations; no active regressions |
| P2 / goal 0.2 | Baseline A/B, explicit lines, benchmark slots, market target validation | Reproducible as-of predictions, deterministic settlement, leakage tests |
| P3 / goal 1.0 | Two initial goal strategies, policy decisions, outbox, shadow candidate tracking | Peak-load SLO report, expiry/retry/race tests, shadow isolation |
| P4 | Legacy adapters, deterministic historical replay, identical-input parity, prepared confirmation | Same snapshot, history, config, cooldown and evaluation time; exact parity or approved differences; sole active sender |
| P5 / goal 1.1–1.2 | New goal variants, shadow tactical scenarios, corner/card upgrades, priority polling experiments | Independent versioned evaluations, coverage and no active regression |
| P6 / goal 1.3 | Calibration, early vs confirmed validation, market research | Predefined holdout and operational gates, approved cutover |
| P7 / goal 2.0 | Controlled promotion, legacy retirement, advanced models if justified | Stability, rollback, operational runbook |

DISABLED / SHADOW / ACTIVE flags separate from notification ownership. Feed legacy and new adapter from identical normalized observations; preserve historical features, config, cooldown and evaluation timestamp. Parity categories MATCH, EXPECTED_DIFFERENCE, REGRESSION, INSUFFICIENT_DATA. No guaranteed 50% API savings. Additive migrations; canary by league/market; rollback via flags; no destructive changes until stable. Test concurrent claims, worker crashes before/after HTTP, lease expiry, stale retries, newer snapshot before send, VAR, quota exhaustion, restart, provider outage, abandoned fixtures, shadow leakage and cold-path contention.

## 11. Deployment profiles and security

Deployment owner and final host unknown. Gemini's assumption of dedicated compute is not confirmed. Profiles: (A) constrained shared 1 vCPU/2 GB droplet, existing application competes for resources; (B) dedicated personal PC, Ryzen 5 5600X (6c/12t), 32 GB RAM, 1 TB SSD expandable to 2 TB, NVIDIA 3060 OC (assumed RTX, verify); (C) dedicated cloud host sized after load test. PC is a plausible initial host, not a capacity/uptime guarantee. GPU unnecessary for initial CPU statistical models. Prefer Linux LTS + Compose, wired network, no sleep, auto-start/restart, UPS if feasible, remote private VPN, off-host encrypted backups and tested restores, disk monitoring and retention, power/internet outage recovery. Avoid exposing PostgreSQL/Redis or opening unnecessary public ports. Residential connectivity/CGNAT, power, physical security, patching and remote access are operational risks. Measure CPU/RSS, DB connections/pooling, Redis TTL/eviction, disk IOPS/growth, queue age and network latency under representative peak load. Size physical workers only after measurements; preserve cold/hot isolation. Use least privilege, non-root containers, pinned dependencies, secrets outside git, sanitized logs (including bot tokens), HTTPS if public, backups and restore drills. No GPU or cloud dependency in architecture.

## 12. P0 instructions for Codex

Read-only repository audit only; bounded approved API diagnostics, no migrations, no active strategy changes, no live Telegram tests, no quota overruns. Inspect existing corner/card tasks, data collection, DB models, Celery/Redis/PostgreSQL topology, indexes, connection limits, notification routing and dedup. Map side effects and dependencies. Verify endpoint coverage (statistics vs events), xG/inside-box missingness, elapsed/extra semantics, observed refresh/endpoint synchronization by league, actual API quota and terms, Telegram rate-limit assumptions. Measure existing latency where safe; report unavailable measurements rather than invent. Inspect legacy stoppage behavior, snapshot ordering, concurrency, candidate compatibility and actual deployment capacity. Deliver architecture map, gap/risk table, measured baseline, additive migration plan, rollback plan, proposed P1 acceptance tests and blockers. Stop for approval.


### P0 scenario evidence checklist

Produce a matrix by competition, season, period, statistic, team or combined scope, side and bookmaker where known. Distinguish unsupported, disabled, unobserved and available. Check favorite strength, elimination rules and aggregate scores, event confirmation, reversals, restarts, blocked shots, clock resolution, market snapshots and verified halftime totals. Include lower divisions. Missing market access can still permit an unpriced tactical study. Capture the last usable statistics and odds minutes separately.

Reuse these findings for historical A0. The historical A0/A1 proposal remains the first reporting PR after shared contracts and parity, independent of P0. Require no parallel clock, collector or feature implementation.

## 13. Alert policy specification and worked example

The following policy details and §15 gates apply to new strategies. No policy implementation in P1. Use typed Python registrations through P3. The YAML below illustrates future configuration only. Consider parsing in P5 after parity and defer Admin editing until justified. Implement a minimal shadow path before richer predicates.

### 13.1 Separate four decisions

| Owner | Decision | Output |
|---|---|---|
| analytics | Which versioned conditions match this immutable observation? | StrategyEvaluation with evidence, scope, quality and reason codes |
| opportunities | Which tactical episode is open and what changed? | Candidate with anchor, team, state, expiry and revision |
| signals | Which configured market and alert action qualify now? | Auditable policy decision and optional exact signal |
| notifications | Who receives this eligible message? | Existing transactional outbox and destination record |

Compute shared features once per observation. Evaluate every enabled strategy independently. Many strategies may support one alert. One strategy may feed several explicit policies. Preserve all contributors without adding their probabilities or counting correlated observations as independent votes.

### 13.2 Configuration contract

From P3 start with version-controlled typed configuration validated against registered strategy IDs, feature types, models and market capabilities. Resolve team roles to stable team IDs at the anchor. Reject unknown operators, conflicting versions, unsupported periods and missing dependencies. Keep configuration declarative. No arbitrary Python or SQL. Store immutable revisions, effective time and hash. Pin episodes to their revision while enabled. Apply §15 retirement rules on disable or rollback. A disable switch always blocks dispatch.

Illustrative YAML for a shadow experiment. Two updates are a proposed demo parameter. Model and gate references must resolve before enabling the policy.

```yaml
id: favorite_lead_first_half_team_under
version: 1
mode: SHADOW
period: FIRST_HALF
sequence:
  - require_all: [favorite_chasing_goal, sustained_team_pressure]
  - event: favorite_takes_lead
    require_confirmed: true
  - require_all: [favorite_pressure_declines, lead_still_valid]
    consecutive_fresh_updates: 2
    min_post_restart_match_seconds: 60
    reset_on: [pressure_recovers, observation_gap]
cancel_on: [goal_reversed, score_changed_again, red_card, period_ended]
market:
  statistic: CORNERS
  subject: FAVORITE_TEAM
  settlement: FIRST_HALF
  side: UNDER
  line_source: EXACT_ACTIVE_HALF_POINT_QUOTE
model: first_half_team_corners_remaining_v1  # hypothetical, gated by P0 evidence
gates: first_half_team_under_trial_v1
action: MARKET_ALERT
conflict_policy: HOLD_OPPOSING_SIGNALS
route: corners
```

Define named conditions as pure versioned rules. Support all, any and veto predicates within a step and ordered transitions between steps. Missing mandatory evidence yields UNKNOWN and blocks confirmation. For the demo, chasing means level before the goal, with favorite status established pre-match. A transition from behind to level requires a different rule. Tie pressure to same-team shot, blocked-shot and corner rates over covered windows. Freeze window lengths, minimum activity, decline threshold, maximum observation gap and expiry before the experiment. Validate that sufficient first-half time remains. A restart or stationary match clock cannot count as reduced pressure.

Configure message intent separately from market side. WATCH records tactical interest, MARKET_ALERT requires a priced forecast, UPDATE links a changed condition to a previously delivered alert, and SUPPRESS records a reason without sending. Default WATCH and UPDATE to internal only. Allow competition, phase, team scope, period, side, quote age, model threshold, minimum price, edge, cooldown, route and allowed action per policy. League and bookmaker capability restrictions override policy preferences. Later expose draft, validate, preview replay, publish and rollback in Django Admin with an audit log.

### 13.3 Worked replay at nominal two-minute polling

| Observation | Evidence available then | Proposed shadow action |
|---|---|---|
| 28′ | Favorite pushing at 0–0, three team corners | Open pressure episode |
| 30′ | Feed reports 1–0 | Hold affected pending pressure-based alerts immediately |
| 32′ | Lead confirmed and restart observed | Baseline post-goal observation, no under yet |
| 34′ | First valid decline observation | Continue watching |
| 36′ | Second valid decline, team still on three, opponent attacking | Evaluate favorite first-half team under only |
| 38′ | Pressure returns before dispatch | Invalidate pending candidate and record reason |

Times illustrate possible observations, not guaranteed event times. A decision at 36′ requires adequate post-restart coverage and all §15 gates before dispatch. The 38′ row tests a delayed queue or a post-send update. Count distinct fresh observations with advancing match time. No interpolation. Do not use full-match cumulative pressure as a substitute for a covered post-restart interval. If restart or confirmation cannot be established under the provider contract, skip this strict variant and measure the missing evidence.

If the team has three corners and its exact first-half line is under 4.5, it wins with zero or one further team corner through first-half stoppage. A fifth loses. At count c and half-point line L, evaluate P(remaining ≤ floor(L) − c). Reject an already exceeded line. Use a period-specific model including expected added time known then. Settle using verified first-half counts under the quote rules. A late full-time total cannot reconstruct them.

A match-total under needs its own policy, combined forecast, both teams' pressure evidence and exact total quote. An opponent surge can disqualify that market while leaving the favorite-team case open. Goals, second-half and full-time markets are separate. If the provider lacks the team quote, retain a research observation only. Never substitute a nearby line, scope or period.

### 13.4 Resolution, delivery and audit

- Evaluate league availability, feed quality, current score, period, model eligibility, quote identity, freshness, suspension, price and edge. Recheck the authoritative state and quote before dispatch. An unavailable quote can leave an unpriced observation, never a priced alert. A changed line requires rescoring.
- Group agreeing policies by fixture, statistic, resolved subject, period, settlement rules, bookmaker where known, line and side. Keep one selected forecast and all supporting evidence. Apply existing delivery deduplication separately. Opposing directions for the same market family default to hold for review, including different lines. Different scopes are independently gated.
- A confirmed lead invalidates only policies whose predicates depend on the old state. Never edit a delivered over into an under. Preserve original settlement and optionally link a context update. Require independent qualification for any opposite signal. A reversal closes the lead episode and triggers fresh evaluation. Repeated polls cannot reopen an episode without a new qualifying transition.
- Persist source observation IDs, availability timestamps, episode and revision, rule and policy versions, evidence, vetoes, forecast, exact quote, reason, supersession and delivery linkage. Use optimistic concurrency and the existing atomic outbox. Shadow decisions cannot suppress live v3 or own a notification. Replay and batch backtests have no external side effects.

### 13.5 Acceptance and evaluation

Test a lead versus equalizer, reversed goal, stale duplicate, restart delay, goal at 45+ with no confirmation time, opponent surge, unsupported team market, suspended quote, count already above the line, and a first-half stoppage corner that changes settlement. Test two strategies agreeing, contradictory sides, a configuration rollback and a previously sent alert that must retain its original outcome.

Compare three variants on later fixtures at identical decision times using only information available then. Use a minute/score/count baseline, a lead-only model and a lead-plus-confirmed-decline model. Report early lead-only opportunities separately to measure confirmation delay. Include all eligible episodes, including those that expired before confirmation. Separate team and total results. Report unique fixtures, missing evidence, observation and quote coverage, time left, remaining corners, calibration, Brier score and simulated returns only when exact prices and outcomes exist. Cluster uncertainty by fixture. A tactical pattern alone does not establish a market advantage.

## 14. Replay and research gates

Keep three independent axes. Input is live or recorded. Strategy deployment is disabled, shadow or active. Notification ownership is an explicit live-only permission. Batch backtesting calls the same replay runner. The reactive, prepared and early variants in §8 are timing experiments. A replay of an active configuration may simulate delivery decisions but cannot issue requests, poll hints, notifications or production writes. Only eligible live owners reach the real outbox.

Order by recorded availability with deterministic ties. Use a virtual UTC clock and separate period-aware sporting clock. Preserve actual two-minute sampling gaps, delayed publication and corrections. Never count repeated payloads as independent pressure confirmations without freshness evidence. Freeze data cutoff, version hashes, thresholds, tolerances, observed durations and quality policy. Report insufficient evidence when faithful reconstruction fails.

For the original corner question compare the first generated combined v3 alert per fixture in domestic leagues versus international club competitions. Select before checking coverage. Compare the second 15-minute corner increment minus the first, separately report two 10-minute increments and next-15 production. If statistics end at 81, latest nominal anchors are 51, 61 and 66 respectively. A same-half 15-minute lookback and 30-minute follow-up are then jointly impossible in the second half. Report missingness by minute and competition. Do not fabricate boundaries from final totals. For new scenarios include eligible observations without legacy alerts, keep all expirations and assess price availability separately.

## 15. Post-review implementation gates

### P0 · Evidence before implementation

Follow §12. Inventory actual repository paths and database retention, including a capability matrix by competition and market. Separate live from prematch coverage. Check restart evidence independently of score confirmation and confirm whether elapsed seconds are measured or derived from integer minutes. Record sample sizes, source and observation dates. An absent quote in a small sample is unobserved. Do not infer provider-wide absence. Report unavailable host measurements as unknown. Deliver the audit, migration and rollback options and P1 tests for review. No application changes in P0.

### P1 · Frozen implementation boundary

Implement normalized observations, period-aware clock and precision, deterministic ordering and quality, same-period 5/10/15/30-minute windows, immutable as-of context, pure ScenarioEvaluation and StrategyEvaluation types and §3A synthetic consumers. Facts such as pre-match favorite must be supplied as immutable inputs known at evaluation time. Scenario code has no I/O, mutable history, wall clock, polling or side effects. It may consume precomputed rolling features. No opportunity tables, timers, sequence counters, YAML engine, policy editor or production integration.

**Test.** Evaluate the identical frozen 36′ context alone and after a 34′ evaluation. Compare canonical domain output excluding execution metadata. Assert identical results, unchanged inputs and no hidden mutable state. Rebuilding the window from a lone 36′ snapshot would change the input and invalidate this test.

### P3 · Stateful decisions and retirement

Only opportunities derives transitions, stores prior evidence, increments confirmations and resets sequences. Policy definitions supply parameters. Apply the following tests to the strict post-goal experiment when introduced.

- After a 30′ goal, 31′ and 32′ polls without a verified restart cannot confirm. Hold only until expiry. On verified restart establish a baseline. Count distinct fresh advancing observations only after a proposed 60 match seconds from restart, using post-restart-only evidence for the decline measurement and a separately frozen pre-goal comparator. Require two qualifying updates. Match time is a spacing proxy, never evidence of uninterrupted play. Skip the strict variant if clock precision or restart provenance cannot establish the rule. Test gaps, a new stoppage, insufficient time, pressure recovery and halftime.
- Retire disabled or rolled-back revisions in a durable authoritative registry shared across workers. Record effective time and retain immutable historical definitions for replay. Check retirement before evaluation, atomically at signal commit and again before dispatch. On retirement invalidate open CANDIDATE and ARMED records with POLICY_RETIRED through the existing recovery path even if no further observation arrives. Suppress unsent outbox work. Keep sent and uncertain attempts and settlement intact. An HTTP request already in flight cannot be recalled.
- Test v2 rollback to v1 before confirmation, after enqueue, during a stale worker claim and without another poll. Expect no new v2 dispatch after retirement is observed, no reassignment to v1 and no duplicate attempts.

### Market and quota gates

For the first-half favorite-team under, require confirmed restart, adequate statistics and verified halftime settlement to research the strict hypothesis. Keep research unpriced if exact team/period quotes are unavailable. WATCH is internal only. If a configured MARKET_ALERT lacks the exact active quote at decision time, record SUPPRESS with MISSING_MARKET_QUOTE and create no priced signal or delivery. Never substitute full-time combined odds. Defer the specialized pricing model until coverage is demonstrated. Retain a distinct missing-evidence reason when tactical confirmation itself is impossible.

Shadow consumers cannot request faster polling. A separate collector experiment may change cadence only under an explicitly budgeted, versioned collection policy with fairness limits and its own comparison cohort. Replay has no live side effects. Test that enabling a shadow strategy alone leaves request count, polling priority, live decisions and notification ownership unchanged.

**Release status.** Read-only audit recommended. P1 remains conditional on reviewed P0 findings. No repository, database, provider or production behavior was verified in this document review.
