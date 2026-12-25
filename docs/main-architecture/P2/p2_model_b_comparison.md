# Model B and the paired goal benchmark

December 23, 2026 · Offline development archive · G2 approved December 23, 2026

Model B scored better on 4,546 shared predictions from 311 fixtures in
21 competitions. Both paired loss intervals include zero. Retain A as
the reference and test B on later unseen fixtures before choosing a default.

| Lower is better | A linear | B empirical | B minus A, 95% interval |
| --- | ---: | ---: | ---: |
| Brier | 0.16659 | 0.16237 | −0.01020 to +0.00207 |
| Natural log loss | 0.50582 | 0.49480 | −0.02641 to +0.00446 |
| Expected calibration error | 5.98 pp | 1.31 pp | Descriptive |

The target is another goal by regulation FT. Each slot has equal weight.
For uncertainty, resample whole fixtures with replacement 2,000 times
(seed 20261223), preserving their paired slots. The intervals are
percentiles of paired mean loss differences. Log loss floors the
observed class probability at 1e-15. Calibration uses ten equal-width
probability bins and weights absolute bin gaps by prediction count.

## Where predictions differed

| Target minutes | Pairs | A mean | B mean | Observed | A Brier | B Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 10–45 | 2,194 | 86.17% | 88.79% | 88.65% | 0.09934 | 0.09878 |
| 50–70 | 1,473 | 61.12% | 70.38% | 67.82% | 0.21661 | 0.21437 |
| 75–85 | 879 | 26.41% | 41.02% | 39.93% | 0.25061 | 0.23394 |
| All | 4,546 | 66.50% | 73.59% | 72.48% | 0.16659 | 0.16237 |

The largest change was late in regulation. The time bands are descriptive
and were inspected after scoring. They do not define new alert thresholds.

## Reproduction

From the same restored PostgreSQL archive, use a new output path per run.

```sh
python manage.py benchmark_goal_models --before 2026-12-23 \
  --output db_dumps/p2-model-ab-20261223.jsonl
```

The [command](../../../bet_app/apps/matches/management/commands/benchmark_goal_models.py)
prints a JSON summary and writes a JSON line per slot. The local
artifacts are under ignored `db_dumps/` with stem `p2-model-ab-20261223`
and suffixes `.jsonl` and `-summary.json`. Reproduction requires the
same snapshot because final-result updates affect historical availability.

The archive contains 30,695 samples across 560 monitored fixtures from
December 5–22 UTC. All samples normalized. The 16 scheduled slots per
fixture yielded 8,960 unique records. Of those, 1,139 missed the clock
window and 1,938 lacked eligible pre-match evidence. A predicted 5,883
times. B required additional scoring history and skipped 1,172 of these.
Of 4,711 common predictions, 165 lacked a usable outcome. The exclusions
were 92 NS, 45 PEN, 15 AET and 13 FT observations where a team's recorded
score later decreased. Both prediction runs agreed on every probability.
Including those 13 as ordinary settlements in the preliminary run gave
Brier 0.16724 for A and 0.16324 for B.

## Estimation and restrictions

[Model A](p2_goal_baseline_a_and_benchmark_slots.md) and
[Model B](../../../bet_app/apps/matches/goal_empirical.py) use the same
pre-match scoring estimate, Poisson settlement and half-point line.
[Paired replay](../../../bet_app/apps/matches/goal_comparison.py) binds
the first eligible observation at the target or one minute later in the
same half. A uses (90 − minute) / 90. B estimates the remaining fraction
from earlier FT games across competitions at the same observed minute
and period. It requires 20 prior fixtures and 20 total goals. The first
valid observation per fixture and minute is frozen before checking for
score reversals. Both its capture and final update must precede the new
kickoff. Target results enter training only after that fixture's replay.

Let N be historical fixtures, G total goals and R goals remaining.
The pooled share is R/G. For at least 20 matching observations, group by
absolute score gap (0, 1, 2+) and presence of a red card. With n matches
and r remaining goals in the group, the exposure multiplier becomes
`((r + 30 × R/N) / (n + 30)) / (G/N)`. The 30-fixture prior shrinks
small groups toward the pooled rate. At N=40, G=80, R=60, n=20 and r=20,
exposure is 0.65 versus 0.75 pooled. Unknown reds or sparse groups use
the pooled rate. Context applied to 3,189 paired predictions.

These research choices were fixed before scoring. The remaining rate
implicitly includes historical stoppage goals. Cross-competition pooling,
polling patterns and reconstructed availability limit generalization.
The archive measures score probabilities only. Executable market prices,
profitability and live alert efficacy require separate validation.
The owner approved the [future validation plan](../P3/goal_shadow.md) at G2. Reserve the final holdout for P6.
