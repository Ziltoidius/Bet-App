# P1 offline match observation normalization

The first P1 slice implements the fixture-detail input in
[roadmap v2.3 §15](../Football_Analytics_Master_Roadmap_v2.3.md#p1--frozen-implementation-boundary).
The [pure normalizer](../../../bet_app/apps/matches/observation_normalization.py)
accepts a saved fixture detail plus its immutable capture identity and
timing. The [offline entry point](../../../scripts/normalize_p1_observations.py)
verifies each successful response's SHA-256 and fixture ID before
normalizing it.

From the repository root, use the original run ID each time:

```sh
.venv/bin/python -B -m scripts.normalize_p1_observations \
  /Users/ziltoidian/Dev/Projects/Bet_P05/full-match-2026-12-10 \
  --run-id full-match-2026-12-10
```

The command writes JSON Lines to standard output. Use the approved
local capture directory for any saved output and follow its retention
rules. Only the full-match fixture-detail format is supported in this slice.

- An observation preserves fixture, season and team identity, raw status,
  elapsed and stoppage minutes, regulation score, and per-team counters.
  Missing counters remain null. Invalid counters have explicit flags.
  xG retains decimal precision through a string representation.
- Response completion is the recorded availability time. Start and
  headers timestamps are recorded separately. Provider observation
  time remains unknown. Clock precision is a minute when elapsed is
  valid. Extra time is flagged as out of regulation and uses only a
  separately reported regulation score.
- Failed or interrupted attempts emit a gap with the same capture ID.
  Duplicate manifest rows, a response from a different fixture, and
  conflicting team IDs raise errors. Distinct captures with identical
  payload hashes retain distinct observation IDs.

Verified repeatable output for 231 December 10 observations and ten
December 11 observations plus one recorded URLError gap. Offline checks
covered zero versus missing, invalid counters, decimal xG, stoppage
precision, extra-time scope and incompatible team identity.

Legacy and statistics-only adapters, rolling feature construction, and
shared scenario evaluation are separate work. This slice has no database
schema, scheduler, provider or Telegram integration. Broader P1
implementation and promotion remain subject to the roadmap review.
