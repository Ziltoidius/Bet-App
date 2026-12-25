# G1 review — offline P1 foundation

Review date December 22, 2026 (Mexico City). Scope is the
[roadmap v2.3 P1 exit gate](../Football_Analytics_Master_Roadmap_v2.3.md#10-migration-and-release-plan)
and [frozen implementation boundary](../Football_Analytics_Master_Roadmap_v2.3.md#p1--frozen-implementation-boundary).
G0's conditional offline disposition remains in force.

**Disposition: technical PASS for offline P1.** The original review found
an uncovered clock case. The follow-up correction and regression
suite passed. Owner review for P2 can use this evidence.

| Acceptance area | Result | Evidence |
| --- | --- | --- |
| Observation normalization, missing versus zero, and legacy inputs | Pass | Existing acceptance checks and 274-observation legacy replay documented in the preparation record. New metric absence in older observations yields a missing endpoint. |
| Deterministic order, duplicate, late observation, correction and gap | Pass | Acceptance tests and direct synthetic replay with shuffled input, duplicated capture, failed request and a decrease followed by a rebound. Earlier output remains stable as later observations arrive. |
| Same-period rolling windows | Pass on tested regulation clocks | Direct check of all four exact-minute durations (5, 10, 15, 30), missing anchor across halftime, and known nonzero stoppage. |
| Ambiguous period-clock boundary | Pass after correction | Original failure: A synthetic first-half 42′ anchor followed by first-half 47′ with extra null produces an ANCHORED five-minute window. The original implementation checked the extra field without enforcing the nominal absolute elapsed range. The subsequent correction rejects the out-of-range clock. |
| Shared scenarios and frozen context | Pass | Both synthetic consumers share one scenario result. Favorite evidence tests, canonical serialization of frozen 36′ output alone and after 34′, and nested immutability checks passed. |
| Existing corner, card and notification regression suite | Pass | 55 matches tests passed using a dedicated PostgreSQL test database and blank live integration credentials. Two earlier SQLite failures were PostgreSQL advisory-lock functions unavailable in SQLite. |
| Concurrency and deployment boundary | Pass for current offline scope | Pure evaluator, per-invocation history, no live task or migration dependencies. Stateful confirmation and production parity remain later gates. |

## Original finding and required correction

[regulation_minute](../../../bet_app/apps/matches/observation_replay.py)
should validate the declared absolute-minute convention against the
nominal half boundaries before accepting an anchor or current endpoint.
Preserve the raw observation and expose ineligible or uncertain clock
status. Reject first-half elapsed beyond 45 and second-half elapsed
outside 45–90 for the initial regulation-only window policy, including
when extra is missing. Keep known stoppage evidence visible and avoid
inventing exact seconds. Add regression vectors for both halves,
including legal boundaries, nonzero extra, missing extra outside
regulation bounds, and same-half windows on valid minutes.

A read-only aggregate of the 30,695 restored observations found zero
first-half rows after minute 45, zero second-half rows after minute 90,
and zero second-half rows before minute 45. The reproduction is
synthetic. It identifies a contract robustness gap rather than an
observed production incident.

## Reproducible checks

- Ruff check for the observation, replay, legacy adapter and scenario
  modules, scenario tests and offline commands passed.
- SQLite run of focused modules with migrations disabled produced 34
  passes and two advisory-lock errors. PostgreSQL superseded that run.
- The full matches suite used local Compose PostgreSQL with an isolated
  test database name and disabled live credentials. Pytest created a
  fresh test database and returned **55 passed** with migrations enabled.
- Direct synthetic replay checks passed for the four supported windows,
  zero, missingness, corrections, explicit capture gap, halftime,
  nonzero extra, duplicate/permutation and fixed-context canonical
  purity. The ambiguous-clock vector above failed acceptance.

The G1 hold was lifted by the correction and regression checks below. S02–S06 research, unavailable real favorite provenance,
market feasibility and production timing remain recorded separately
at their later applicable gates. Review made no product-code changes.

## Clock correction and gate rerun

Valid regulation windows use absolute elapsed minutes 0–45 in the
first half and 45–90 in the second. A clock outside those bounds
produces an INELIGIBLE_MATCH_CLOCK trace with all windows marked
INELIGIBLE_CLOCK. The observation stays in the trace and does not
advance accepted history. This also allows a later valid clock to
be processed after an erroneous high minute.

A valid nominal minute with extra null or zero can be used as an
integer-minute anchor under the existing precision convention.
A reported nonzero extra minute remains visible with ineligible
windows. Extra-time and shootout phases are OUT_OF_REGULATION.
The raw elapsed and extra fields are preserved for future
stoppage-aware research. No match-clock seconds or provider freshness
are inferred.

Added 19 regression cases covering both halves, missing and explicit
extra, legal boundaries, known stoppage, extra-time phases and the
next valid observation after a contradictory clock. The focused
suite returned **29 passed**. The full matches test suite on a fresh
dedicated PostgreSQL test database with migrations enabled and
blank live credentials returned **74 passed**. Ruff and diff checks
passed. This completes the G1 technical acceptance checks for offline P1.
