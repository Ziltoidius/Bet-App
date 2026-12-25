# Football analytics architecture progress

Last verified December 23, 2026 (Mexico City).

Use this tracker to find the current status and the next action for each
roadmap step. Use [v2.3](Football_Analytics_Master_Roadmap_v2.3.md) for current planning,
with §15 controlling revised scope. [v2.2](Football_Analytics_Master_Roadmap_v2.2.md)
records the review proposal and [v2.1](football_analytics_platform_master_roadmap_v2_1.md)
provides context for the earlier audit. The [shared change record](../project-requirements/changes/2026-12-08-football-analytics-architecture.md)
holds the detailed evidence and decisions. See the [roadmap review](roadmap-review/README.md)
for the post-P4 audit and [Claude handoff](roadmap-review/claude.md).

## Phase and gate status

| Phase | Work status | Gate disposition |
| --- | --- | --- |
| P0 · Audit and feasibility | Audit completed for offline P1 | Conditional GO for offline contracts at owner request. [Closeout](P0/p0_v2_3_closure.md). Live feasibility risks remain tracked. |
| P0.5 · Prospective capture | In progress | G0.5 entry approved for the scoped captures. First pilot verified. Full-match validation and continuation checks remain open. |
| P1 · Shared contracts and league policy | Offline normalization, legacy adapter, replay, rolling windows and shared S01 preparation completed. | G1 technical PASS for offline P1. [Review](P1/p1_g1_review.md). Full matches suite passed on PostgreSQL (74 tests). |
| P2 · Baselines and benchmarks | Complete | G2 approved by owner December 23. [Paired comparison](P2/p2_model_b_comparison.md) and [validation plan](P3/goal_shadow.md). |
| P3 · Goal shadow pilot | In progress | [Local policy and opportunity tracking](P3/goal_shadow.md) active. G3 pending. |
| P4 · Legacy alert parity | In progress | [P4 frozen replay and team identity investigation](P4/README.md). G4 pending. |
| P5 · Evidence-led improvements | Not started | G5 pending. |
| P6 · Untouched holdout evaluation | Not started | G6 pending. |
| P7 · Canary and cutover | Not started | G7 pending. |

## P0 audit checklist

See the [v2.3 remaining checks](P0/p0_v2_3_remaining_checks.md) for the repository evidence, extract checklist and G0 review packet.

| Step | Status | Evidence or remaining action |
| --- | --- | --- |
| Map collectors, models, jobs, alert ownership and side effects | **Completed** | [Offline dependency map](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#offline-dependency-map) |
| Establish and verify read-only PostgreSQL access for scoped diagnostics | **Completed** | [Export reader and verification](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#first-export-verified) |
| Inventory saved captures, known history gaps and comparator input selection | **Completed** | [Capture inventory](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#capture-inventory) and [legacy comparator audit](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#legacy-comparator-input-audit) |
| Verify legacy export availability and sample coverage | **Completed** | Three regulation fixtures and 129 saved observations. [Replay readiness](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#p0-offline-replay-readiness) |
| Verify subscription and bounded diagnostic quota | **Completed** | 300,000 requests/day and 1,200/min verified at preflight. Live batch diagnostic consumed 16 requests. [Batch result](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#live-batch-diagnostic-result) |
| Verify documented batch size and live two-fixture response shape | **Completed** | Documented maximum of 20 IDs. Ten paired observations verified for a two-ID batch. [Batch result](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#live-batch-diagnostic-result) |
| Measure peak legacy traffic, fallbacks and remaining overlap budget | Open | First overlap checkpoint shows a 513-request drop in shared daily headroom over 27 minutes. Peak usage and endpoint attribution still need a representative busy window. [Checkpoint](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#p0-remaining-evidence-and-first-matchday-checkpoint) |
| Measure batch freshness against standalone feeds | Open | Both clocks advanced and reported counters agreed, but corners and cards did not change during the comparison. Find a paired window with observed changes and compare with the request offset. |
| Measure provider delay against independent observations | Open | Timestamp visible goals, corners and cards on 3–5 matches, with reference delay and polling uncertainty. Four manual fixtures have saved score comparisons. The isolated production restore recovered both December 12 fixtures. Absolute on-field timing remains uncertain. [Production reconciliation](P0/p0_december_12_production_reconciliation.md) [December 12 audit](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#december-12-manual-logs-and-local-database-audit) [Event log guide](P0/p0_manual_observation_guide.md#2-independent-events) |
| Build a league/season coverage matrix and check timing | **Completed for observed coverage** | [Matrix](P0/p0_v2_3_capability_matrix.md), 30,695 observations across 32 competition-season groups. Exact freshness and period settlement are separate evidence gaps. |
| Review published market settlement rules | **Completed** | Caliente card counts and booking points differ from the yellow-only forecast target. [Market findings](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#g0-batch-market-and-deployment-feasibility) |
| Observe actual market availability and feasibility | **Availability review completed**; feasibility open | Log permitted live market observations with exact line, scope, period, price and open/suspended state. Confirm authorized storage and applicable rights before using odds. Economic feasibility and usable alert lead time remain open. [Market log guide](P0/p0_manual_observation_guide.md#3-market-observations) |
| Measure local deployment baseline | **Completed** | Local disk, Docker memory, service usage, PostgreSQL connections and Redis settings measured. [Deployment snapshot](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#g0-batch-market-and-deployment-feasibility) |
| Validate deployment target and recovery | Open | Confirm target host and owner. Check peak worker/queue load, database indexes and contention, backups and restore, Redis recovery and delivery constraints. |
| Draft replay and numerical evaluation acceptance | **Completed** | [Replay acceptance draft](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#draft-replay-acceptance-for-g0-review). Approval and preregistration remain pending. |
| Close G0 | **Conditional GO for offline P1** | [Closeout](P0/p0_v2_3_closure.md) records observed evidence, owner request, migration approach and outstanding live risks. Promotion remains gated. |

## P0.5 capture checklist

| Step | Status | Evidence or remaining action |
| --- | --- | --- |
| Approve isolated storage, scoped quotas and seven-day local retention | **Completed** | [Operator authorization](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#g05-operator-authorization). Expiry is recorded and cleanup is manual. |
| Prepare and verify the first live pilot | **Completed** | Thirty responses verified for La Liga fixture `1570410`. [First pilot evidence](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#december-9-pilot-evidence-and-continuation-decision) |
| Build and verify the offline timeline for the first pilot | **Completed** | Thirty polls retained, 28 paired with earlier match context. [Timeline verification](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#offline-timeline-verification) |
| Prepare, test and schedule full-match captures | **Completed** | Two fixtures on December 10 and one on December 11. [Schedule and budgets](../project-requirements/changes/2026-12-08-football-analytics-architecture.md#full-match-capture-scheduling) |
| Verify scheduled full-match run artifacts | **Completed** | Two fixtures reached FT with final counts. One Championship run ended in the first half on a recorded poll failure. [Run verification](P0/p0_v2_3_remaining_checks.md#2-completed-full-match-file-check) |
| Reconcile full-match manifests and verify continuation | Open | Extend offline extraction to the full-match format. Verify restart behavior, alarms, timestamp integrity and reproducible extraction before proposing expansion. Preserve provider and storage/retention constraints. |

## v2.3 scope changes to track

| Step | Status | Next action |
| --- | --- | --- |
| Audit scenario reconstructibility in P0 | Reviewed; evidence gaps retained | Extend the coverage matrix by competition, season, period, metric and market scope. Verify frozen pre-match strength, aggregate score where applicable, goal confirmation and reversals, independent restart evidence, measured clock precision, and halftime totals. Record source, date, sample size, and last usable stats and odds minutes. |
| Align the P1 draft with §15 | **Completed for offline preparation** | Keep the snapshot and provenance mapping. Define immutable as-of context, same-period 5/10/15/30-minute windows and pure ScenarioEvaluation and StrategyEvaluation. Prove that goals and corners consume the same TRAILING_FAVORITE result and that a frozen 36′ context yields identical output in isolation and after a 34′ evaluation. |
| Stateful opportunities and alert policy | Deferred to P3 | Plan transitions, confirmations, expiry, retirement, outbox and typed policy registration under P3. YAML parsing can be considered in P5 after parity. Admin editing remains deferred. |

## P1 preparation

- [x] Map [demo contracts](P1/p1_offline_demo_contracts.md) to the existing fixture, statistics and policy inputs.
- [x] Document the synthetic snapshot example, first five-minute window and acceptance cases.
- [x] Record limited G0 disposition for offline P1. Contract review continues under v2.3.
- [x] Implement and verify the offline fixture-detail normalization slice. [Verification](P1/p1_observation_normalization.md)
- [x] Implement and verify [deterministic replay and same-period rolling windows](P1/p1_deterministic_replay.md).
- [x] Draft [synthetic shared-scenario acceptance cases](P1/p1_synthetic_scenario_test.md).
- [x] Implement legacy normalization, shared scenario evaluation and new metrics. [Evidence and tests](P1/p1_shared_scenario_and_legacy_preparation.md)
- [x] Document existing strategy integration boundaries for P4 parity.
- [x] Record [G1 review](P1/p1_g1_review.md).
- [x] Correct ambiguous out-of-range period clocks and rerun the gate. Policy persistence, Django admin, additive migration and rollback will be reviewed before the relevant live integration.

## Offline admin demo

Open Live match samples in Django admin and choose Strategy demo or Replay
match. The read-only S01 preview uses hypothetical favorites. The
[corner and yellow-card plan](P1/corner_and_yellow_card_catalogue.md)
defines the next experiments after G2 review. Local Telegram delivery is disabled.

## Local goal pilot and December 24 review

The owner requested early local research during P2. Two roadmap
rules run across available live competitions. Review Goal alerts in Django
admin with the Yesterday filter for December 23 in Mexico City. Check
Goal samples for match and statistics coverage. Record distinct fixtures,
hits, misses, pending and ungraded alerts by rule and competition.
Count matches hit by both rules separately when comparing strategies.
Inspect missing anchors, incomplete statistics and score corrections
before changing thresholds. The first day is a diagnostic sample.

1. Collect the frozen 400-fixture validation cohort with A as reference and B as challenger.
2. Review P3 shadow outcomes and compare observed traffic with the [durable benchmark](P3/goal_shadow.md#durable-benchmark-and-simulated-outbox).
3. Compare corners and cards against legacy on common fixtures in P4.
   Use P5 for versioned changes, P6 for untouched holdout evaluation and
   P7 for controlled rollout after review.

## Updating this tracker

Update a row when the evidence or decision changes. Mark a step
**Completed** when its stated scope has been verified and link the
verification. Keep draft deliverables and completed scheduled setup
separate from implementation and run verification. For open items,
record the next concrete check. For gate decisions, record the date,
reviewer, evidence, thresholds, disposition and rollback in the shared
change record, then update the phase table here.

Raw captures stay in the approved local storage. The tracker links to
the change record so its verification summaries remain available after
raw evidence expires.
