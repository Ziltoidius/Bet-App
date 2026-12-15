# Football Analytics Platform — Master Roadmap v2.1

**Revision:** 2.1 · 8 December 2026  
**Status:** Final reconciled planning specification; not implementation evidence.  
**Decision:** Conditional GO for P0; conditional early GO for P0.5 once its independent safeguards pass; **NO-GO for P1–P7 until their respective gates are approved.**

See the [architecture progress tracker](architecture_update_progress.md) for completed steps, evidence and open gate decisions.

## 1. Executive decision

The next milestone is evidence, not a more elaborate platform. Establish whether sufficiently fresh, reliable football data can support useful, reproducible statistical signals for configured leagues and markets. Preserve existing production corner and yellow-card alerts. Goals remain the first new native analytics family.

This document supersedes the controlling sections of Master Roadmap v2.0 where they conflict. It reconciles Claude's review (`observaciones.md`), the Gemini architectural patch addendum and the agreed League Capabilities and Market Availability addendum. Original roadmaps and catalogue remain historical research references; they do not authorize implementation. No further theoretical review is required before collecting evidence.

### Scope and boundaries

- Configured top European competitions plus selected lower divisions; the actual list and seasons come from the repository, not assumptions.
- API-Football first; Django, PostgreSQL, existing Celery/Redis deployment and Telegram where appropriate.
- Prospective collection, replay, goal/corner/card research and staged migration. Statistical forecasts, available markets, human usability and economic evidence are separate questions.
- No automated wagers, account automation, external AI inference in the hot path, unapproved data purchases, or new production notifications during research.
- No claim of profitability or provider coverage without evidence. A statistical signal is not a betting recommendation.

## 2. Execution sequence and authority

| Phase | Deliverable | Responsible role (proposed) | Indicative engineering effort* | Gate |
|---|---|---|---|---|
| P0 | Safe read-only audit and feasibility measurements | Engineering/audit lead | 1–3 days plus live observations | G0 |
| P0.5 | Minimal prospective raw capture | Data engineering + operator | 1–2 days setup; continues during later phases | G0.5 |
| P1 | Minimal shared foundation and capability policy | Engineering lead | 3–5 days | G1 |
| P2 | Reproducible baselines and benchmarks | Statistical lead | 3–7 days plus data | G2 |
| P3 | Limited goal and early-variant shadow pilot | Engineering/statistical leads | 3–5 days | G3 |
| P4 | Legacy corner/card parity | Engineering + existing alert owner | 3–5 days plus matchdays | G4 |
| P5 | Evidence-led improvements only | Engineering/statistical leads | Scope after pilot | G5 |
| P6 | Untouched out-of-sample assessment | Statistical lead + operator | Data-dependent; weeks/months or longer | G6 |
| P7 | Approved canary, rollback, eventual retirement | Deployment owner | 1–3 days plus stability window | G7 |

*Planning ranges, not commitments; repository, people, hosting and data availability are unknown. Roles must be assigned before implementation. Collection may run in parallel with audit work after its own gate; it must not wait for P1. Phase numbering is not a strategy or model version.

**Authority:** Project owner approves gates and budgets; existing production alert owner approves parity/cutover; deployment owner provides credentials and monitoring; statistical lead signs the preregistered evaluation. One person may hold several roles. Each gate records date, evidence links, accountable reviewer, thresholds, disposition (GO / HOLD / STOP), and rollback. Gate failure never silently authorizes the next phase.

## 3. P0 — safety before diagnostics

### G0-entry: enforce isolation technically

Do not merely put restrictions in an agent prompt. Before any connected diagnostic:

- Use a separate audit environment and a sanitized dump or a database login with read-only grants and read-only transactions. Verify the effective role cannot write, run migrations or invoke write-capable maintenance routines. Do not use shared production credentials.
- Remove Telegram bot tokens, production write credentials and task publishing access; disable schedulers and workers in the audit environment. No external alert tests.
- Use an isolated provider key where allowed, or a hard request-count/rate limiter that includes retries. Proposed maximum: **100 provider HTTP requests total across P0, no more than 5/minute, and 90 minutes of connected diagnostic runtime**, further reduced to the verified spare quota and provider limit. Require operator approval of the actual cap; stop automatically at either boundary. No quota probing by brute force. TV observation may span separate matches without additional API traffic beyond this budget; request additional approval if needed.
- No repository edits, migrations, service restarts, altered live scheduling or production instrumentation during P0. If measurement needs an edit, propose a separate patch.
- Redact credentials, personal data and request headers. Report only necessary aggregated evidence.

If these controls cannot be enforced, do offline code/capture inspection only and explicitly mark connected diagnostics blocked.

### Audit work order

1. Map repository files and symbols: existing collectors, enabled leagues/seasons, schedule, task queues, Django models and migrations, settings, dependencies, corner/card conditions, notification ownership, deduplication, settlement, cooldown, historical state and side effects.
2. Determine whether legacy already captures per-poll payloads/stats, whether they are immutable and reconstructible, and what existing alert/outcome history can be reused. Inspect prior alerts without treating selected alerts as an unbiased benchmark.
3. Measure provider delay on **3–5 observed matches** spanning available top/lower divisions: independently timestamp visible goals/corners/cards against TV or another authorized reference, note broadcast-delay uncertainty, then record first provider observation, clock/score/stats synchronization and polling intervals. If event reference precision is unavailable, label lag interval/unknown rather than inventing a timestamp. No live Telegram send.
4. Verify subscription, effective daily/minute limits, current baseline usage, retries and actual spare quota. Test whether batched fixture IDs return refreshed live score, events and statistics together; confirm maximum batch size, number of required endpoints and whether statistics lag events.
5. Measure per league/season coverage, missingness, corrections and observed cadence of xG, shots, SOT, inside-box/blocked shots, corners, fouls, cards, red cards and timing fields. Audit existing stoppage-time behavior, elapsed/extra semantics and synchronization following goals/VAR.
6. Establish market availability via lawful manual observations of relevant Mexican bookmakers; distinguish pre-match from live offerings, lines and suspensions. Verify provider licensing, storage/retention and authorized odds access before collection. Do not scrape or bypass controls.
7. Audit deployment topology: CPU/RAM/disk, DB connections/indexes/transactions, Redis role/eviction/TTL and backups, worker contention, existing latency and group-level Telegram constraints. Report unavailable measures separately.

### G0 exit

Deliver an architecture/dependency map with exact file/symbol references, coverage matrix, raw measurement log with timestamps and uncertainty, quota budget including overlap, existing alert/outcome inventory, licensing/retention notes, initial economic/latency feasibility assessment, numerical evaluation protocol proposal, additive migration/test/rollback plan and assigned owners. Stop for owner review before P1.

## 4. P0.5 — collect irreplaceable live data now

**Purpose:** Preserve the prospective observation stream before developing normalized contracts or strategies. A missed matchday cannot reliably be reconstructed from final statistics.

**G0.5 entry (independent of full P0 completion):** Operator signs off storage/use terms, retention and security, write destination isolated from production, duplicate-poll budget and hard rate limits; confirms storage capacity and minimal collector scope. Prefer passive copying of already authorized legacy captures if complete; otherwise a separate bounded collector with no production changes.

Minimal append-only record: capture ID, provider/endpoint/request parameters without secrets, fixture IDs, league/season where known, request start/end UTC, received UTC, provider timestamp nullable, HTTP status/error, unmodified response JSON (where licensed), checksum, collector version. Preserve repeated observations and corrections; dedup only accidental reprocessing of one capture, not distinct polls with identical payloads. Record failed polls/gaps, quota consumption and final status/results. Keep capture files or isolated table with manifest, compression, access control, retention expiry and backups. No normalization framework, migrations to live DB, candidate engine, live strategy execution or notifications.

Collect passive timestamped market observations from day one where authorized: bookmaker, fixture, period, side, exact line, quoted decimal price if observable, open/suspended/unknown, observation UTC, source/method and rules reference. Manual sampling is acceptable; do not reconstruct prices from later information. Record missing odds explicitly. Odds capture is asynchronous and must not block football data; lack of lawful odds access blocks value claims, not authorized statistics research.

**G0.5 continuation:** Confirm restart recovers without duplicate request storms; manifest integrity, UTC clocks, reproducible sample extraction, observed coverage, quota/storage alarms, and documented gaps. Halt on license uncertainty, budget breach, production impact or security failure. Capture remains research-only even if feasibility is later rejected.

## 5. Simplified architecture

```mermaid
flowchart TD
  A[API-Football or existing captures] --> B[One bounded collector]
  B --> C[Raw capture and normalized snapshot]
  C --> D[Shared as-of features and capability checks]
  D --> E[Pure versioned rules and probability baselines]
  E --> F[Batch immutable evaluations and predictions]
  F --> G[Eligible signal and atomic outbox]
  G --> H[Claim and final validity check]
  H --> I[Telegram: authorized active only]
  C --> J[Cold replay, benchmarks, outcomes]
  F --> J
```

Reuse existing Django models and module boundaries; no mandatory file moves. PostgreSQL durable source of truth; Redis only for existing broker/reconstructible cache, never canonical state. Thin Celery orchestration. Start with **two logical lanes** (live, cold); ensure live notification work is not starved, adding dedicated notification capacity only if measured contention requires it. Keep ordered per-fixture processing, stable IDs, short transactions, bounded concurrency and idempotent writes. Batch synchronous evaluation audit records; do not use one DB transaction per rule. Retain matched/rejected/skipped with reasons and reproducible inputs.

Use simple provider/legacy adapters, pure strategies and a registry, shared feature functions, gradual replacement and transactional outbox. No separate predictive microservice, generic Specification framework, custom domain-event bus, candidate state-machine/CAS infrastructure, four mandatory worker pools, Kafka, Kubernetes or external inference. Add complexity only against observed bottlenecks with written justification.

### P1 minimal contracts

Reuse existing tables or additive schema where necessary; these are logical records, not mandated separate models:

| Record | Required semantics |
|---|---|
| Fixture/event + snapshot | Canonical mapping, league/season, teams, immutable capture reference, observation ID/time, raw timing, period/status, score, per-team statistics, source timestamp nullable, quality and corrections |
| As-of feature context | Snapshot, historical cutoff/inputs, applicable windows, effective duration, versions and quality |
| Evaluation/prediction | Strategy ID/revision, model revision, configuration hash, snapshot, MATCHED/REJECTED/SKIPPED + reasons; market identity, exact frozen line, score, probability nullable |
| Signal/outbox | Eligible evaluation, destination, expiry, stable dedup identity, delivery status, lease/token, attempt history |
| Benchmark/outcome | Fixture/grouped slot, selected observation or MISSED, model/strategy versions, frozen outcome definition, final result and correction history |

Retain raw and derived periods separately. Regulation incl. stoppage only; no extra time or shootouts in initial markets. Use same-period 5/10/15/30-minute deltas; never bridge halftime. Preserve unavailable vs zero; distinguish missing field, partial coverage, corrected counter, unknown age and known stale. Counter decrease invalidates affected window unless a documented replay correction resolves it. No invented seconds from integer elapsed; unchanged values do not prove staleness or freshness. Preserve out-of-order observations for research but never let old data overwrite current state. Use a single sequential writer initially, database uniqueness and monotone accepted revision; test behavior under retries/restarts.

Pre-register boundary tolerance (initial proposal ±60s for rolling-window anchor where time precision permits), require actual observations at both endpoints and report effective duration. Suppress evaluation when coverage does not meet the declared rule. Track blocked shots explicitly if used. Historical team/referee baselines require verified independent source, dated backfill and as-of cutoff; defer features lacking these.

## 6. League capability and market policy (mandatory P1)

Do not add three Boolean columns to League. Centralized configuration, preferably reusing existing league models, must separate three dimensions:

| Dimension | Key | Values |
|---|---|---|
| Provider capability | competition, season, provider, metric | SUPPORTED / PARTIAL / UNSUPPORTED / UNKNOWN |
| Bookmaker default availability | competition, season, bookmaker, exact market/period | AVAILABLE / LIMITED / UNAVAILABLE / UNKNOWN |
| Strategy execution policy | competition, season, strategy/market, optionally destination/bookmaker | DISABLED / SHADOW / ACTIVE |

Keep evidence source, observed date, effective range, editor, revision/config hash and notes; record per-fixture market observations separately. Defaults are not guarantees of live availability. Initial new combinations default to DISABLED until configured, or an explicitly approved SHADOW research assignment; never automatically ACTIVE. Preserve existing legacy active behavior until reviewed, without changing flags underneath it. Admin UI: manual editable policy, validation, filters by league/season/market, reason/audit trail. No automated market discovery until authorized and justified.

Every strategy declares required and optional features, target market, period, scope and version. Evaluation sequence:

1. Check research/execution policy, then required provider coverage, then actual snapshot completeness/timing.
2. UNSUPPORTED required metric → skip; PARTIAL/UNKNOWN may be evaluated in approved research only if all required data is actually present and valid. Missing required value → skip with reason, never zero.
3. SHADOW records evidence but cannot enqueue active messages. Unavailable/unknown bookmaker market may remain research-only; ACTIVE needs separately approved league-market-strategy policy and usable market evidence.
4. Keep shared underlying stats if useful for other markets. Disabling corners as a betting market does not delete corner statistics used in goal models. Disabling a strategy does not necessarily reduce calls when stats share a response.
5. No disabled/unavailable market drives extra polling; approved research polling must have a separate explicit budget if ever introduced.

League-specific baseline preferred when adequately sampled; otherwise validated shrinkage to comparable competition groups and then broader baseline, with provenance recorded. Evaluate by league, season, market and version; avoid assuming top-division models generalize to second divisions. Maturity belongs to league-market-strategy combination, not entire league. Unknown or thin samples remain shadow. Illustrative league settings are not coverage evidence.

## 7. Collection cadence, budget and real feasibility

Start by validating uniform **60-second batched polling** where provider terms, refresh behavior and quota permit. Treat Claude's reported 20-ID maximum and Pro 7,500/day as source-review assertions, not verified entitlement. With B verified IDs per call and N active fixtures at poll t, expected detailed requests/day = sum over polls of ceil(N_t/B) × endpoints required. Include discovery, halftime/final reconciliation, history, legacy overlap, failed calls/retries and odds sources separately. At constant 100 active minutes and one batch, illustrative detailed volume is 100 calls, not 100 calls per strategy. Claude's estimate of ~600 peak-day batch calls is conditional, not a budget.

Reserve initially 20% of confirmed daily and minute capacity for retries/finals and operational variation; operator sets actual hard limits after measuring legacy. Never exceed approved quota. If batches do not contain refreshed stats, choose lowest sufficient uniform cadence or reduce research coverage; do not degrade legacy. Record missed observations and reasons. Pause unnecessary halftime calls, allow bounded final reconciliation, respect backoff/rate limits, avoid burst overlap.

No adaptive polling, priority hints, 20–30-second intervals or candidate-based scheduling in initial scope. Reconsider only if measured provider cadence, lead time and quota support an experiment with matched coverage and budget.

### End-to-end timing

Primary feasibility metric is actual event/reference → observable provider data → alert acceptance → human review/market observation, with uncertainty. Log request start/end, local monotonic processing stages, synchronized UTC, provider timestamps only when trustworthy, local receive, persist/evaluate/commit, dispatch/acceptance, and permitted manual human/market observations. Telegram acceptance is not phone receipt. Report p50/p95/p99 (small sample limitations), coverage, misses, error/expiry rates and stage distributions by league. Unknown source age must remain unknown.

Proposed initial feasibility gates, to be locked with owner before inspecting validation data:

- Define useful human review window H per market by direct observation; starting research hypothesis H=60 seconds from observable event, not a provider promise. Measure actual time-to-market change/suspension and human review time.
- In technical pilot, target ≥90% of sampled relevant events with total elapsed time below H and ≥10 seconds of usable review margin before observed invalidation/suspension, where measurable. If sample is small or timing uncertain, mark HOLD and extend, not pass. If lag alone exceeds H for most observed events, stop pursuing live actionable scope for that market/league; consider slower statistical research.
- Internal receipt-to-acceptance p95 ≤3s and p99 ≤8s are secondary diagnostic targets, not primary feasibility. Validate with isolated simulated delivery until authorized active cutover. Do not optimize milliseconds against minute-scale provider delays.

## 8. Probability baselines and reproducible benchmarks (P2)

Start transparent, with independent market probability models; share mathematics not unvalidated parameters. A = linear remaining exposure from pre-match home/away expected counts; B = empirical remaining scoring share by period/time, then fitted score/red-card context; C = optional live pressure covariates only after B is validated. Use 5/10/20 historical matches as candidate features, home/away, attack/defense and shrinkage; no future match result or retrospective correction in live input. Estimate stoppage from evidence. No universal tied-score or red-card multiplier.

For total regulation goals, current goals C, half-goal line L and N ~ Poisson(λ_remaining), with F(k<0)=0:

- P(over L)=1−F(floor(L)−C); P(under L)=F(floor(L)−C).
- P(at least one more)=1−exp(−λ_remaining).
- Over C+0.5 means at least one additional goal; under C+0.5 means no additional goal; under C+1.5 permits one. Do not emit for already-settled lines. Team and BTTS distributions deferred; total-only Poisson cannot represent both teams scoring.
- Linear exposure is comparator, not claim Poisson is correct. Validate dispersion and calibration before alternatives.

Compare against non-model empirical event rates for same league/group, minute, score and frozen line, and against timestamp-matched market-implied baseline where both sides/prices are lawfully observed. For decimal prices O and U on complementary outcomes, probabilities proportional to 1/O and 1/U can be normalized for a simple margin-adjusted comparator; retain raw prices and method. Missing, suspended, mismatched or stale quotes exclude only paired market comparison, not general benchmark. Market probability is not necessarily executable value.

### Benchmark protocol

Every conventional five minutes 10,15,…,85, use first **available valid same-period** observation at or after target within 120s, permanently bind its ID. Define 45' as first-half regulation endpoint only if valid in first period; never substitute second-half kickoff. Second-half 60' = 15 minutes into 2H regardless of first-half extra. If no eligible observation mark MISSED; preserve observed offset, gaps and precision. Never replace with later correction. All monitored fixtures, eligible/non-triggered/missed included; report denominator. Align all models on identical observations, lines and outcomes. Do not treat repeated observations or variant signals within one fixture as independent.

## 9. Strategy hypotheses and early shadow work (P3–P5)

Select **two primary goal strategy families with at most three registered primary variants**; optional early variant is a separately labeled exploratory comparison until registered for a new holdout. Full v2 catalogue is historical backlog, not a release requirement. Exact hypotheses below are unvalidated v2 starting points; lock definitions, feature freshness and thresholds in a registry before analysis.

| ID / initial revision | Conditional scope and experimental rule | Frozen target |
|---|---|---|
| GOAL_OVER_01_XG / 1 | 35–45 first half or 55–82 second half; last10 combined shots ≥4, SOT ≥2, inside-box shots ≥2, valid xG delta ≥0.30; total reds ≤1 | FT over C+0.5 |
| GOAL_OVER_01_SOT / 1 | Same scope, shots ≥4, SOT ≥3, box shots ≥2, total reds ≤1; no xG requirement; evaluate independently including on xG-covered matches to assess comparability | FT over C+0.5 |
| GOAL_UNDER_01 / 1 | 60–80 second half, last15 combined SOT ≤1 and box shots ≤1, pre-match expected total ≤2.60, no reds | FT under C+0.5 |

No xG fallback under the same version. Define observable xG availability and synchronization proxy (required valid endpoints, no correction, measured league/provider update cadence); identical xG values do not establish freshness and source-specific age may remain unknowable. If quality cannot be demonstrated, keep xG variant exploratory or skip. Under C+1.5 and tied-only are separate hypotheses, not automatic primary comparisons.

Corrected windows for deferred v2 strategies (always require actual valid same-period data): GOAL_OVER_03 25–45/60–80; GOAL_BTTS_01 60–80; GOAL_OVER_RC 50–78 minimum last5, and require verified last10 red event timing; GOAL_UNDER_02 75–82 (two nonoverlapping 15m windows). GOAL_OVER_02, GOAL_OVER_FH, GOAL_UNDER_03 and TEAM_OVER/UNDER remain deferred; first-half rule requires sufficient anchor resolution, explicit first-half model; all deferred rules need explicit score context, frozen line and settlement definitions before registration. Preserve v2 for full thresholds, not active execution. Legacy corner/card definitions to be audited; new corner rates, blocked/box pressure, foul/referee/team discipline research only after sourced backfills and parity.

### How rules, probabilities and notifications fit

Rule = candidate selection and human-readable evidence, not calibrated forecast. Evaluate probability independently on as-of snapshot and exact line. Shadow stores rule results even if probability unavailable; future eligible active signal requires registered validated rule + approved calibrated probability threshold + current data/market/policy checks. Numeric threshold and minimum uncertainty margin must be selected from training/pilot based on approved objective and locked before holdout; until then active is forbidden. No conflicting active opposing sides for same fixture/period/line; if opposite sides qualify, suppress both with CONFLICT and retain both evaluations. Overlapping concordant rules consolidate delivery, retaining each result. Do not silently shift target line or replace early prediction after outcome changes.

### Early predictions without a separate engine

Test an earlier rule threshold on the same immutable observation stream (one lower-threshold variant recorded before outcomes). Store early evaluation, predicted line/score, timestamp, model/strategy revision and independent outcome. Record subsequent standard-rule evaluation on same frozen line when possible, plus absent confirmation, expiry, misses and false candidates. Compare all early cases, not only confirmed subset. Attribute lead time to decision timing, not hypothetical pre-rendering savings. No candidate/armed state machine, priority polling, prepared-confirmed workflow, CAS or sub-release train. Use explicit immutable evaluation joins; no active early notifications. Promote an early variant only through a newly preregistered independent gate and evidence of incremental benefit.

## 10. Delivery safety and parity

Implement only when P1 is approved and P3 requires isolated tests. Active production dispatch remains untouched until G7. Atomically persist eligible signal + outbox; post-commit wakeup and periodic sweeper use same claim function. PostgreSQL SELECT FOR UPDATE SKIP LOCKED (or proven equivalent on installed DB), token + lease, commit before network HTTP. Check token on finalization. Recover provably pre-send failures; if HTTP outcome ambiguous (read timeout/crash after request), mark UNCERTAIN and do not automatically retry. Record external message ID when returned. Retry only confirmed retryable failures with backoff/Retry-After, enough validity and budget. No exactly-once guarantee.

Canonical non-null dedup key includes fixture, period, market, side, team sentinel, frozen decimal line sentinel and destination plus approved policy window. Enforce DB uniqueness; NULL uniqueness loophole must be tested. Reuse existing cooldown policy until replacement approved. Keep independent delivery states and statistical outcome (PENDING/WON/LOST/VOID/UNRESOLVED).

Before sending, check latest snapshot/fixture, current policy, active period, quality, target line unsettled, score/red cards/relevant counters unchanged or freshly reevaluated; conservative suppress on material change, unknown synchronization, HT/FT/suspension or expiry. No complex revalidation service initially. Following goal/VAR, suppress until score/events/stats reconcile; if freshness cannot be proven, skip. Residual race between last check and HTTP remains. Proposed TTL hypotheses: signal expires after min(30 seconds from decision, remaining measured usable window), dispatch floor 5 seconds; timeout fits both lease and TTL. Owner locks per-market values from feasibility; no candidate TTL infrastructure (early research records are immutable). No live send before TTL and expiry tests pass.

Telegram group/chat limits must be verified; topics are not independent quota guarantees. Shadow persists only; optional diagnostics to separate authorized test group, never production group. Payload template: fixture/league, score, minute/period, exact market and line, concise recent evidence, model/version, probability if calibrated, data age/unknown, decision and expiry, clearly labeled shadow/test where relevant. No unsupported confidence language.

### P4 legacy parity plan

Begin with **offline or isolated shadow replicas** of legacy pure logic using identical raw/normalized snapshots, as-of history, configurations, cooldown state and evaluation timestamps. No rewiring active tasks in P4 without separately approved migration. Legacy polling remains production owner; budget any temporary duplicate collector before running it and prefer existing captures. Classify MATCH / EXPECTED_DIFFERENCE (approved) / REGRESSION / INSUFFICIENT_DATA. Compare exact targets/lines, eligibility, reasons, timing, cooldown/dedup and stoppage/correction behavior. Expect no unjustified differences. Do not claim 50% API savings before measurement. At cutover only, feed both from one collector if parity and safe pilot prove it.

## 11. Statistical evidence and explicit gates

Preregister before examining validation outcomes: primary 2–3 variants, exact targets, eligibility, dataset and exclusion rules, timestamp pairing tolerance, primary metric, minimum meaningful effect, multiple-comparison correction, sample/power analysis, splits, stopping rules, latency and coverage thresholds. Owner must approve; proposed numerical thresholds below are design defaults, not observed results. If thresholds need revision after pilot, register a new protocol and holdout.

Chronological fixture-grouped training/validation/untouched holdout (initial 60/20/20 only if adequate), walk-forward development; no later corrections or final scores in features. Cluster uncertainty by fixture and account for league/season and repeated slots; Holm correction for registered primary comparisons. Report paired Brier score/log loss, calibration, coverage, hit rate descriptively, confidence intervals, alert volume, missingness, availability, latency and drift. Compare same as-of line/minute/score observations, including non-triggered slots. Report both overall and league-market strata, with sample counts. Do not infer profitable execution from hit rate.

### Proposed measurable release gates

| Gate | Required evidence and decision |
|---|---|
| G1 (P1 completion) | G0 approved and collection lawful/budgeted; deterministic replay, HT/stoppage, corrections, missing vs zero, duplicate/out-of-order, restart and admin policy tests pass; zero active behavior changes; no schema destruction. |
| G2 (P2 completion) | Probability bounds, complementarity/monotonicity, no-leakage/settled-line tests, deterministic slots and outcomes all pass; report baseline and market pairing coverage including misses; signed preregistration. |
| G3 (P3 completion) | At least two matchdays technical shadow pilot; ≥95% scheduled captures and ≥90% eligible benchmark slots per tested league (unless preregistered stricter/adjusted before pilot); zero shadow-to-active notifications; no budget violation; load/lease/timeout/expiry/concurrency tests, p95/p99 and observable freshness report. Poor coverage restricts league/feature scope rather than filling zeros. |
| G4 (P4 completion) | At least two representative matchdays of parity; 100% comparable cases match or have approved expected difference, zero unexplained regressions, insufficient-input reasons reviewed; single active production owner and dry rollback verified. |
| G5 (P5 completion) | Only measured bottlenecks/new hypotheses justified; same-stream early experiment complete or explicitly deferred; any extra collection budget approved; no regressions. |
| G6 (P6 completion) | Independent chronological holdout; primary paired Brier score improvement ≥0.01 absolute versus same-state baseline with multiplicity-adjusted 95% interval excluding zero; no material calibration deterioration (proposed calibration error ≤0.05 on adequately populated bins); compare against matched market baseline also, require positive improvement with uncertainty excluding zero before claiming incremental market-predictive value. ≥80% valid price-pair availability in intended actionable cohort; feasibility timing gate met; adequate power independently per promoted scope. |
| G7 (P7 completion) | Owner approves only specific validated league/market/version/destination; deployment-host load and recovery test; canary one league-market with one active owner; observe ≥2 representative matchdays without duplicate sends, stale/expired sends, unexplained legacy regression or quota breach; rollback tested; retire legacy only after separate stability approval. |

400 fixtures is an initial collection milestone (~48 per full round in original five-league assumptions; verify real schedule, expanded leagues and selection). Not a release gate. 50 independent signals exploratory; 200 at 60% hit rate gives roughly ±6.8 percentage points 95% binomial interval before clustering. Detecting small improvement requires power calculation for paired metric and within-fixture dependency; ~1,000 observations may be an order-of-magnitude starting point, not a guarantee. Rare red-card strategies may take seasons. Do not promote underpowered strata or multiply variants to find winners. If insufficient data, remain SHADOW; never relax holdout criteria after results.

**Abandonment / pivot:** After a preregistered enough-powered holdout, if the confidence interval excludes the minimum meaningful improvement or market comparison fails to show benefit, stop development of that variant for active use. If lawful matched prices or actionable timing cannot be obtained, abandon actionable-value claim for affected scope and retain descriptive research if worthwhile. If quota, licensing, cost or production safety cannot be met, stop collection or narrow coverage. Statistical accuracy alone does not prove economic value; any economic research must separately account for margin, availability, delay and actual rules; no automated wagers.

## 12. Deployment, observability and rollback

Host undecided: constrained cloud, dedicated operator PC (Ryzen 5 5600X, 32 GB RAM, 1 TB SSD, optional RTX 3060 per prior discussion) or other infrastructure. Hardware not guaranteed available or reliable; GPU unnecessary for initial statistical models. Docker Compose as existing conventions permit, private access (VPN if remote administration needed), secrets outside repository/logs, restricted service roles, wired network/clock sync, automatic restart, monitored disk and external tested backup. No public endpoint requirement for outbound notifications. Verify power/network continuity, backup restore, DB connections, cache eviction, CPU/RAM/storage, queue oldest age, error counts and acquisition/loss. Run load tests on actual target host before G7. Preserve licensed raw data within retention schedule; delete/expire according to approved policy, track manifest and replay limitations.

Additive migrations only, feature flags and explicit owner mapping; no destructive migration in parity. Canary rollback: disable new active sender, restore verified legacy owner/schedule, stop additional collector if quota/production threatened; retain immutable audit data, quarantine unsent outbox and suppress stale retries. Stop on any duplicate or stale active alert, unexpected regression, quota/terms violation, security incident or sustained measured latency failure. Review restart and recovery before resumption. Retire legacy separately after sustained stability and operator approval.

## 13. Decision register and source reconciliation

| Review item | v2.1 disposition |
|---|---|
| Claude B1–B5 | Accept: empirical audit, early authorized odds, useful latency, P0.5, enforced safety. |
| A1–A3 | Accept corrected windows & deterministic slots; uniform batch polling conditional on actual freshness/quota. |
| A4 | Modify: reject separate predictive engine and prepared-confirmed path; preserve early hypothesis as shadow variant. |
| A5–A8 | Accept: power/preregistration, conflicts, distinct xG variants, explicit rule/model eligibility. |
| A9–A10 | Accept: owners/effort, overlap budget and isolated parity before rewiring. |
| M1–M6 | Accept simplification, group limit verification, uncertain delivery no blind retry, null-safe uniqueness, sourced backfill, message fields, post-goal synchronization, separate usability/dispatch timing. |
| Gemini addendum | Retain atomic outbox claim, expiry floor, lightweight latest-state check, same-input parity and slot tolerance; modify queue counts, host assumption, universal invalidation/market-specific service and claimed savings. |
| League addendum | Accept required registry, separate provider/bookmaker/policy axes, admin configuration, feature gating, research-only option, shared-stat retention, segmented baselines and validation. Adaptive-polling integration deferred. |

**Source inventory:** Master Architecture Roadmap v2.0 (`football_analytics_platform_master_roadmap_v2.md`, 665 lines, including original roadmaps and Gemini reviews); Claude `observaciones.md` dated 2026-12-08; Gemini `Football Analytics Platform — Architectural Review & Codex Patch Addendum.md`; agreed Architectural Addendum — League Capabilities and Market Availability in Football Monitoring Stack conversation. Keep these originals unchanged. This edition is standalone for execution; deferred full experimental catalogue and historic appendices remain in v2. References to supplier facts from reviews are not independently verified here.

## 14. Unresolved assumptions / required decisions

| Unknown | How to resolve | Blocks |
|---|---|---|
| Existing repo, schema, IDs, tasks and live captures | P0 inspection | P1 |
| Exact league list and bookmaker offerings | P0 coverage inventory and manual observations | League-specific activation |
| Provider timing, xG freshness, clocks, event/stat synchronization | P0 match observations/P0.5 longitudinal evidence | Live feasibility/model eligibility |
| Batched endpoint shape, actual subscription, overlap cost | P0 bounded diagnostic & quota ledger | Collection cadence |
| Licensing, raw retention and authorized odds source | Operator verifies terms | Relevant P0.5 captures/value research |
| Human usable window and market suspension | Passive reference observations | Actionable scope |
| Historical backfill, referee/team features | Proven source and as-of dataset audit | Contextual models |
| Adequate paired sample and primary thresholds | Statistical protocol/power and untouched holdout | G6 |
| DB/Django versions, broker, Telegram scope/limits | P0 topology and documentation verification | Delivery design |
| Host access, reliable infrastructure and owners | Operator/deployment owner decision | Load test/canary |

## 15. Immediate handoff to implementation agent

Start with P0-entry controls, then read repository and existing captures. Do not execute migrations, start live workers, change alerts, consume unapproved requests, send Telegram messages or buy services. If connected credentials are unsafe, continue offline and report the blocker. Issue the P0 audit deliverable described in section 3; separately request approval for the smallest lawful P0.5 capture as soon as its entry conditions pass. Begin collection before waiting for a normalized model or P1 design. Report measured evidence and unknowns, not speculative redesign. Stop at gates requiring owner sign-off.

**Definition of done for this roadmap:** engineering can safely begin P0; early data preservation has an independent path; subsequent work is conditional on empirical feasibility, reproducibility, league eligibility, statistical evidence and reversible operations. No implementation or production behavior change is implied by this document.
