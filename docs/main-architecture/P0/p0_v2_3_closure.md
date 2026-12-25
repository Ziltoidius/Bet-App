# P0 audit closeout for offline P1

Evidence cutoff is the December 23, 2026 production snapshot taken
04:19:47 UTC (December 22 Mexico City). The owner requested completion
of P0 and continuation of the P1 contracts. The audit disposition is
conditional GO for offline P1 contracts. Live feasibility and promotion
remain subject to their measured evidence requirements.

## Market observations

The restored fixture rows and saved API observations establish these
fixture identities and dates. The workbook supplies market visibility
observations. A market row is a populated market label, excluding
standalone goal markers and blank template rows.

| Fixture | Teams | Date | Market rows | Open | Closed | Unknown state | Saved observations | Last available API corner quote minute |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1636394 | Brighton – Monaco | Dec 10 | 23 | 22 | 1 | 0 | 62 | 80 |
| 1570489 | Málaga – Barcelona | Dec 12 | 33 | 31 | 1 | 1 | 73 | 80 |
| 1636390 | Braga – Egnatia Rrogozhinë | Dec 17 | 21 | 20 | 1 | 0 | 55 | 79 |
| 1654376 | Real Ávila – Real Madrid | Dec 17 | 25 | 25 | 0 | 0 | 55 | 80 |
| Total | | | 102 | 98 | 3 | 1 | 245 | |

All four matches had observed combined corner, goals, total-card and
both-teams-to-score offerings. PlayDoIt appears in the four match logs
and Novibet appears in the last. Three pre-match rows in the last log
have no bookmaker filled in. The earlier two logs predominantly use a
match-clock reading and American odds. The two December 17 logs use
decimal odds and timed local checks. For the December 17 live checks,
the local date and UTC offset are inferred from the fixture kickoff
and the recorded clock times. All 21 timed Braga checks and 19 timed
Real Ávila checks have a preceding legacy sample no more than 120
seconds old. Maximum age was 117.3 and 117.9 seconds respectively. Two
other Real Ávila live market rows have unknown wall times. Its four
pre-match market rows are separate from the live comparison.

Braga BTTS was seen closed at 14:05, then open at 14:24. The prior API
sample at the closure showed minute four and score 0–0. This bounds
the observed change in availability, with no continuous view of
suspension or reopening. The Málaga corner closure was recorded at a
match clock of 15:11. Earlier Brighton BTTS closure is also descriptive.
Exact settlement period is unclear because the workbook period may
refer to the current half. The provider's stored quote representation
cannot identify the bookmaker or prove equivalence to the manually
observed market. Do not use these observations to compute execution
returns, exact suspension duration or an actionable price comparison.

## Coverage and scenario evidence

The [observed capability matrix](p0_v2_3_capability_matrix.md) contains
111 competition-season-phase groups across 32 competition-season
groups, including Championship, Serie B, Segunda División and other
lower divisions. All 30,695 saved observations reconcile with the
restored count.

| Statistic | Both-side observations | Coverage of all sample rows |
| --- | ---: | ---: |
| Corners | 26,943 | 87.8% |
| Yellow cards | 28,190 | 91.8% |
| Red cards | 26,897 | 87.6% |
| Total shots | 28,317 | 92.3% |
| Shots on target | 28,948 | 94.3% |
| Inside-box shots | 27,079 | 88.2% |
| Blocked shots | 25,382 | 82.7% |
| xG | 26,151 | 85.2% |

The denominator includes every saved phase and missing values. These
counts describe availability, not source accuracy or freshness. The
market inventory has 17,757 saved corner quote snapshots, including
16,285 marked available. Eligible unsuspended and unambiguous quotes
in the audited source occur only at combined match scope, across
31 competition-season groups and both live halves. The exact
bookmaker and settlement period remain unresolved. An absent team,
under or other market in the sample is unobserved.

The dump contains 368 v1 and 249 v2 prediction snapshots and 11 match
analysis observation rows, plus 351 corner alerts, 76 yellow-card
alerts and 1,013 FT fixture rows. Corner projections alone do not
establish pre-match favorite strength. No independent restart clock,
verified aggregate context, or general first-half settlement contract
has been demonstrated. Use explicit synthetic favorite evidence to
exercise the P1 scenario. The strict post-goal under hypothesis
remains deferred pending its evidence and model gates.

Across the four manual event fixtures, all 16 logged goals paired with
saved score changes. Seven were already visible in a saved observation
before the logged stream sighting, and the remaining nine brackets
span the sighting. These comparisons use saved sample times and
unknown on-field broadcast offsets. Yellow-card pairing and the
observed corner ambiguities are in the existing reconciliation notes.
No absolute fast-feed latency claim deems an alert actionable.

## Gate disposition and retained risks

| Evidence item | Disposition |
| --- | --- |
| Repository, legacy and local deployment inventory | Reviewed with measured local baseline. The deployed host's peak performance and recovery still require a deployment audit. |
| Coverage, manual logs, and production snapshot | Reviewed. The imported snapshot and its fixture rows provide reproducible offline evidence. The prior local capture gap and partial Championship run remain documented. |
| Provider budget and batch | Verified plan and bounded batch shape. Peak endpoint attribution and relative freshness during counter changes remain unverified. |
| Market | Manual availability review complete. Exact line, scope, settlement, suspension, and matched prices require further evidence before live policy or market value claims. |
| Scenario and replay | Normalization, replay and rolling windows verified offline. Favorite, verified restart, and aggregate inputs are explicit unknowns in real data unless independently established. |
| Restore and migration | The new production dump restored successfully into a separate local database. P1 uses pure contracts without persistence. Later additive persistence and admin work needs its own migration and rollback proof. |

G0 closeout is limited to the offline P1 contract work requested by the
owner. Continue with the synthetic shared-scenario and frozen-context
purity acceptance cases. P0.5 continuation safeguards and live
diagnostic risks remain tracked. Before promoting any strategy,
resolve the relevant market, timing, quota, settlement and deployment
requirements at their release gates. The retained raw observations
remain subject to their applicable retention policy.
