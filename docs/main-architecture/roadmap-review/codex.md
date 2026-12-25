# Codex preliminary assessment · December 23, 2026

Scope covers the current working tree on feature/football-analytics-architecture
based on 3536c87. This is planning input. Repeat the full review on the frozen
post-P4 snapshot.

1. **P4 coverage.** [parity()](../../../bet_app/apps/matches/management/commands/check_alert_parity.py)
   compares the union of alert keys. A fixture where both systems skip every
   sample contributes zero keys. Introduce a common fixture ledger and count
   skips and mutual non-alerts. Deliberately remove one required input and
   verify that lost coverage remains visible.
2. **P3 outcome attribution.** [evaluate()](../../../bet_app/apps/matches/management/commands/evaluate_opportunities.py)
   derives outcomes from paired reactive alerts. An expired episode and a later
   reactive episode can share a winning market. Report unique markets, episodes
   and confirmed decisions separately. Check unpaired outcomes against an
   independent regulation result before estimating candidate usefulness.
3. **P3 reliability.** [The simulator](../../../bet_app/apps/matches/test_goal_outbox.py)
   inserts a test queue row when record_goal_sample returns newly created
   reactive alerts. A shadow confirmation can occur when that count is zero.
   Exercise that divergence and a newer score before dispatch. Keep the
   synthetic commit measurement separate from end-to-end delivery claims.
4. **P0–P2 provenance.** Rebuild one fixture from archived captures with
   history restricted to the evaluation timestamp. Add a later correction
   and verify earlier features and cohort membership remain unchanged.
   Inspect benchmarks for overlapping development and validation fixtures.

Prioritize data leakage and unintended sends before optimization. These are
review targets. No production defect or gate decision follows from this note.
