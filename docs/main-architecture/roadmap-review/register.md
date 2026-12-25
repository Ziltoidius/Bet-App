# Review register

Baseline pending. Expand to one row per requirement before review.
Allowed dispositions are verified, partial, missing, deviation, intentionally
deferred and needs evidence. Only mark verified with reproducible evidence.

| Scope | Requirement and starting evidence | Codex | Claude | Reconciled disposition |
| --- | --- | --- | --- | --- |
| P0 / P0.5 | [Provider feasibility and capture](../P0/p0_v2_3_closure.md) | Pending | Pending | Needs evidence |
| P1 | [Normalization, ordering and deterministic windows](../P1/p1_g1_review.md) | Pending | Pending | Needs evidence |
| P2 | [Paired scoring and provenance](../P2/p2_model_b_comparison.md) | Pending | Pending | Needs evidence |
| P3 | [Opportunity lifecycle and isolation](../P3/goal_shadow.md) | Pending | Pending | Needs evidence |
| P4 | [Same-input parity and ownership](../P4/README.md) | Pending | Pending | Needs evidence |

## Finding template

Assign a stable ID. Record reviewer references, requirement, file and function,
expected behavior, observed behavior, reproduction steps, evidence, impact,
confidence, proposed fix, effort, owner, retest and disposition. For conflicting
reports record the counterexample and reasoning behind the decision.

Use critical for corruption, invalid conclusions or unintended live sends,
high for wrong decisions or recovery failures, medium for material performance,
coverage or maintenance issues, low for minor inconsistencies and improvement
for optional enhancements. Prioritize by severity and dependencies.
