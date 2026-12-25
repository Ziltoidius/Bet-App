# Roadmap architecture review v1.0

Run after P4 evidence collection and before P5. This is the review plan.
The preliminary [Codex](codex.md) and [Claude](claude.md) notes are separate
from the independent reviews of the final baseline. No audit verdict yet.

## Questions and baseline

1. What did we build compared with [roadmap v2.3](../Football_Analytics_Master_Roadmap_v2.3.md),
   especially §15 and the [recorded decisions](../../project-requirements/changes/2026-12-08-football-analytics-architecture.md)?
2. Which design assumptions fail even if the code follows the specification?
3. Can P5 and P6 proceed without undermining live alerts or holdout integrity?

Freeze the same inputs for both reviewers. Record review date, branch, commit,
migration state, dependency lock, configuration without secrets, archive ID,
UTC cutoff, cohort counts and checksums. Include local changes and untracked
source in a reviewed snapshot or manifest. HEAD alone omits pilot code in
the December 23 working tree. Reserve the untouched P6 holdout.

## Independent review procedure

Give each reviewer the same frozen inputs and the brief below. Withhold the
other report until both are submitted. Use read-only inspection and isolated
test databases. Do not change implementation, schedules or delivery. Preserve
each report under its own dated filename with reviewer, model if known,
baseline, commands, results and scope limitations.

> Trace every P0–P4 requirement through code, tests and operational evidence.
> Challenge the design itself. Draw the as-built collector to settlement
> flow, marking transaction boundaries, clocks, storage and send ownership.
> Identify the most consequential failure in each area below. Supply a
> reproducible example or label the concern unverified. Record negative
> findings and untested paths. Recommend a gate disposition with reasons.

| Review area | Minimum evidence |
| --- | --- |
| Architecture and backend | Dependency map, duplicated policy, Django boundaries, transaction and query review |
| Data and football rules | Missing, duplicate, late and corrected counters, team identity, VAR, halftime and extra time |
| Quantitative methods | History as known at decision time, leakage, calibration, paired denominators, fixture clustering, price availability |
| Reliability | Worker and broker interruption, overlapping collectors, ambiguous sends, stale claims, retirement and local vs production ownership |
| Performance | Compare observed peak fixtures and query load with durable bursts, report p50/p95/p99 and excluded latency |
| QA and documentation | Replay twice, compare outputs, run regression and negative tests, reconcile documented gates against evidence |

## Consolidation

Use the [review register](register.md) to merge duplicates while retaining
both sources. Reproduce disputed results independently. Keep unresolved
differences visible. Publish an executive summary, as-built diagram,
traceability matrix, severity-ranked findings, remediation sequence and
P5 readiness recommendation here. Record owner decisions in the shared
change record. Implement approved fixes separately and rerun affected cases
before closing findings.
