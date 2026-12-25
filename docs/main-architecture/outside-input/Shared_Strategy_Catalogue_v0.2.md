# Football Analytics | Shared strategy catalogue v0.2
Review draft after Gemini feedback • Master Roadmap v2.3 §§3, 3A and 15 govern • Research only

## 1. Decision

Retain S01 as the sole P1 tactical implementation after the P0 review. Keep the other definitions as testable proposals. Preserve corner v3, card notifications and existing polling. Reconcile proposed fields with the actual contracts before adding types. No live eligibility, performance or provider coverage is established here.

| ID | Decision | Reuse |
|---|---|---|
| S01 TRAILING_FAVORITE | Keep | Team goals and corners, opponent card context |
| S02 SUSTAINED_PRESSURE | Revise, compare with a volume-only baseline | Team goals and corners, opponent card context |
| S03 BILATERAL_PRESSURE | Retain volume baseline and add threat variant | Combined corners and goals |
| S04 OFFENSIVE_DECELERATION | Defer until adjacent windows exist | Team slowdown and combined research |
| S05 HIGH_FOUL_INTENSITY | Retire as a shared rule, preserve historical ID | Use team fouls in card strategy |
| S06 LATE_CLOSE_GAME | New context candidate, no urgency inference | Stratify goals, corners and cards |

The thresholds below are demo parameters. Version all changes. Do not merge results across definitions. Features describe measured facts, scenarios interpret those facts at one instant, strategies test market hypotheses, and opportunities alone remember previous confirmations.

## 2. Evidence rules

Use observations available at decision time t. Use intervals open on the left and closed on the right. Stay within one period, include actual boundary offsets and clock precision, and never fabricate an observation. Count only distinct fresh updates with advancing match time. A repeated counter can be a valid zero delta. A repeated or stale payload cannot establish fresh evidence. Unresolved corrections, missing boundaries and negative cumulative deltas invalidate the affected metric. Track coverage separately from quality.

Return TRUE or FALSE when evidence determines the answer, otherwise UNKNOWN. For OR, one verified true suffices. For AND, one verified false suffices. Keep missing-field diagnostics independently. A required unknown propagates to SKIPPED when it prevents a decision. Record subject IDs and reasons. No evaluator owns counters or reads prior calls. Any interval summaries must be computed upstream.

## 3. Scenario definitions and test vectors

### S01 — P1 acceptance anchor

For subject A, require a verified frozen pre-kickoff favorite classification and a usable score. A known absence of a favorite or a different favorite is FALSE. An unknown classification is UNKNOWN. When A is the favorite, return TRUE only if its match goals trail B. No inference about aggregate qualification, pressure or subsequent goals. Reject inconsistent IDs. P0 should inventory available pre-match sources. Freeze the source, version, tie policy and as-of cutoff before empirical comparisons. Do not pick an odds threshold from the synthetic example.

Use a synthetic favorite A at 54′ level, 56′ trailing, 58′ trailing and 60′ level. Goal and corner consumers must reference one shared result per subject and observation. Expect FALSE, TRUE, TRUE, FALSE. Test unknown versus verified no favorite, reversed home and away, stale score and corrected score, duplicate and late observations at ingestion, and identical canonical outputs from identical frozen inputs. P3 owns entry and exit counting.

### S02 — Distinguish volume from persistence

At perfectly regular two-minute cadence a five-minute midpoint may be missing on every evaluation. Retain the original 5+5 split only as a comparator where supported. Evaluate two explicit variants on common eligible observations.

- VOLUME_10 requires at least four team shots over a verified ten-minute window. Two fresh advances are a data check only. Eight observed minutes cannot be presented as ten.
- SPREAD_10 additionally requires evidence of production in separated parts of the window. For the initial synthetic example use covered first and last four-minute segments, (t−10,t−6] and (t−4,t]. Require at least one shot in each. The middle two minutes contribute to volume only. Missing sub-boundaries leave spread unknown when volume qualifies. Derive these segments from existing observations in later research. No new P1 windows or polling. Even this proxy cannot establish continuous territorial pressure.

At 56, 58, 60, 62, 64 and 66 minutes, cumulative shots 0,1,1,2,3,4 pass both checks. Counts 0,0,0,0,0,4 pass volume alone. A missing 60′ boundary with complete ten-minute endpoints preserves volume and makes spread unknown if the other segment qualifies. Compare coverage and additional predictive value against volume alone.

### S03 — Two-sided activity

VOLUME requires at least two shots per side and six combined over ten minutes. THREAT adds at least one shot on target OR one inside-box shot for each side. Never add overlapping shot categories. At 4–2 shots with zero on target and zero inside the box, volume passes and threat fails. If A has one on target and B has zero on target and missing box data, threat is UNKNOWN. Two separate attacking spells can still pass. Compare timing separately where supported. Test whether requiring quality helps goals but excludes corner-producing blocked attempts.

### S04 — General slowdown, deferred

Research initially at 65′–80′ of regulation with two valid adjacent ten-minute windows in the same half. Let E be earlier shots and R recent shots. Require E ≥ 4 and 2R ≤ E. Six then three passes. Six then four fails. Ten then four can coexist with S02. Outside scope, skip the research branch. A goal or interruption contaminating a comparison must be identified separately. The first-half experiment in §4 uses a different rule.

### S05 — Foul feature only

Keep fouls committed by the named team over ten minutes. Compare four or more with versus without a close-score restriction of absolute margin ≤1. A 3–0 lead rejects the restricted variant only. Pre-match referee averages are optional contextual inputs with provenance and sample size. Do not infer tactical intent from aggregate fouls. Verify recipient attribution, second-yellow handling and void rules before grading market results.

### S06 — Late close game, research only

Use second-half regulation minutes 70–90 from the period-relative clock plus 45. First-half added time must not shift this threshold. Separate 90+ if distinguishable. Require absolute margin ≤1. Compare a base cohort and an explicitly named no-red variant. Unknown red counts cannot pass a zero-red gate. A 0–0 at 75′ that qualifies both teams for the next round can satisfy the score condition without either team chasing a goal. Add no independent urgency weight. Keep as a reporting stratum until two consumers need the same rule.

## 4. Cross-market experiments after P1

**A. Favorite pursuing an equalizer.** For the demo require S01 and S02 SPREAD_10 and a one-goal deficit. Evaluate independently over the next ten minutes.

| Consumer | Extra evidence at t | Label |
|---|---|---|
| A corners | A blocked shots ≥2 in ten minutes | A earns at least one corner |
| A goals | A inside-box shots ≥2 and shots on target ≥1 | A scores |
| B cards | B commits ≥4 fouls in ten minutes | B receives a qualifying yellow |

At 66′ A trails 0–1, passes spread and has three blocked shots, one inside-box shot and no shot on target. B has four fouls. Expect MATCHED, REJECTED, MATCHED. Missing B fouls skips only cards. The one-goal requirement already enforces a close score. Evaluate the extra score restriction from S05 outside this subset to avoid a redundant test.

**B. Two-sided attacks.** Compare S03 variants with one-sided matches of similar volume. Measure combined corner counts and any goal in the next ten minutes separately. Keep price, exact period and settlement evaluations independent.

**C. Favorite takes a first-half lead.** Start level with verified favorite A applying pressure. S01 is false. Only the later opportunity workflow tracks a confirmed lead, verified restart, fresh baseline and subsequent confirmations. Test six fully covered post-restart minutes with zero A shots and zero A corners. This measures quiet activity. Require separate pre-goal pressure evidence to infer a decline.

For a 30′ goal and 32′ verified restart, 36′ gives four minutes and cannot qualify. At 38′ the first six-minute window can qualify. At 40′ a second rolling six-minute window can qualify if still quiet. These overlap and are not independent evidence. Two disjoint six-minute windows would finish at 44′. Track time remaining, gaps, new stoppages, reversals, score changes, expiry and quote availability. A six-minute window is a later research extension. No inferred restart from elapsed time alone.

If B attacks more, A's slowdown does not imply combined decline. Require an independent combined forecast. Use verified first-half settlement including stoppage, not the ten-minute label from A and B. Without an exact first-half team quote, keep research unpriced. Preserve previous signals and never automatically flip a delivered over.

## 5. Horizon and validation policy

For ten-minute labels use nominal period time remaining at the decision. At exact boundaries, 35′ and 80′ are the mathematical limits. An optional two-minute safety margin gives 33′ and 78′. Record the chosen margin, precision and outcome definition in the run. Use a conservative bound where displayed minutes are ambiguous. Skip known short horizons, including 83′. Do not use future actual stoppage as an input.

Independently verify outcome coverage. If statistics end at 81′, the latest observable ten-minute anchor from those statistics is 71′. A 78′ decision can be eligible yet ungraded. Separate event feeds may establish outcomes if verified. Report censored cases separately from misses, by competition and minute. Include non-alert observations, freeze versions before testing later fixtures, compare variants on common support, report all coverage losses and cluster uncertainty by fixture. Separate short-term outcomes from exact market performance.

## 6. P1 schema review checklist

Use Gemini's dataclasses as a mapping proposal. Compare with actual repository types before creating any replacement.

- Separate observed, received, available and evaluation times, all timezone-aware. Preserve source precision, raw elapsed and extra, team IDs, observation ID, sequence and correction lineage. Preserve unknown seconds when exact times cannot be resolved.
- Use explicit favorite status UNKNOWN, NONE or TEAM with a validated team ID only for TEAM. Preserve kickoff cutoff, source and version. A supplied null referee baseline must not prevent S01.
- Unknown red cards must never default to zero. Keep per-team and per-metric quality and actual window boundaries. Missing box shots must not invalidate good shot totals. Derive validity consistently from evidence.
- Frozen Python dataclasses still permit mutation through referenced dictionaries. Copy and recursively freeze nested data or use immutable typed tuples. Test mutation through the original input after construction. Keep deterministic serialization and evidence references.
- Follow the roadmap's base context → scenario results → final strategy context order. Include StrategyEvaluation, skipped reasons, subject, definition ID, version, parameter hash, source observation and as-of evidence. Avoid duplicate registries or clocks.
- A window keyed only by duration cannot identify two distinct ten-minute windows. Later use an offset or explicit start and end references. Defer additional segment summaries, restart sequences and all S02–S06 implementation until the relevant gates.

## 7. Review decision

Carry the S01 tests and schema checks to the P0 contract review. Verify actual polling cadence, timestamp precision, half boundaries, historical favorite data, restarts, team-level stats, referee coverage and bookmaker rules. No implementation or production changes are implied. Open decisions are which window variants survive coverage checks and whether S06 adds anything beyond simple stratification.
