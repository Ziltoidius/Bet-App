# P1 offline demo contracts

This draft defines the first replay slice for G0 review. It follows the
[master roadmap](../football_analytics_platform_master_roadmap_v2_1.md).
The demo reads existing captures and synthetic cases through a local entry
point, then emits versioned snapshots and policy decisions. G0 approval
precedes implementation. The draft introduces no migrations, schedules,
provider requests, or Telegram sends.

This is the v2.1 draft. [v2.3 §15](../Football_Analytics_Master_Roadmap_v2.3.md#p1--frozen-implementation-boundary)
governs the next revision. Policy execution moves to P3. The P1 demo
adds stateless shared scenarios and fixed-context purity tests.

## 1. Resolve fixture identity

| Field | Existing source | Demo rule |
| --- | --- | --- |
| Fixture | [Match](../../../bet_app/apps/matches/models.py#L4) and API-Football fixture ID | Use `(provider, fixture_id)` as the portable key. Carry the local match ID only when resolved. |
| Competition and season | [Competition and CompetitionSeason](../../../bet_app/apps/core_data/models.py#L30) | Resolve the provider competition ID and season year to the existing season record. Record unresolved identity explicitly. |
| Home and away | Match team relations and provider team IDs | Match statistics by team ID. Treat a missing side as missing data and reject a contradictory team mapping. |
| Kickoff | Match kickoff or captured fixture detail | Carry a timezone-aware UTC timestamp when known. Kickoff is fixture metadata. |

Use one known fixture and one unresolved synthetic case in the first demo.
A fixture with unresolved competition or season can be inspected offline.
Its policy decision is `SKIPPED` with reason `UNRESOLVED_COMPETITION_SEASON`.

## 2. Build the snapshot

| Field group | Required semantics |
| --- | --- |
| Identity and provenance | Contract version, stable observation ID, fixture key, source kind, and an immutable source reference. Raw input uses capture run, capture ID and SHA-256. Legacy input uses export identity and saved sample ID. Two distinct polls may share the same payload hash. |
| Availability | Use response body completion for a raw poll or persistence time for a legacy sample. Preserve request start and headers time where captured. Provider observation time stays nullable. |
| Period and clock | Keep raw status, elapsed and extra fields. Map known periods to scheduled, first half, halftime, second half, full time or out of regulation. Preserve integer minute precision. Represent unresolved status as unknown. |
| Score | Nullable home and away regulation goals from the source observation. An earlier matched legacy score carries its own sample ID and age. |
| Team metrics | Nullable home and away values keyed by provider team ID. Start with corners, yellow cards, red cards, total shots, shots on target, inside-box shots and xG. Normalize xG as a decimal string for JSON output and flag unparseable values. |
| Data quality | Report missing fields, invalid values, partial sides, counter decreases and any known staleness. Unknown provider age stays explicit. |

Adapt [raw full-match captures](../../../scripts/capture_p05_matches.py) from
fixture, goals and statistics in the same response. Adapt
[legacy samples](../../../bet_app/apps/matches/models.py#L197) using saved
row time. For [statistics-only captures](../../../scripts/build_p05_timeline.py),
keep the source observation time and joined context time separately.
Copy the policy-relevant phase and score only with their join provenance.
Keep failed or incomplete requests as timeline gaps with their capture IDs.

Illustrative synthetic output for a single observation:

```json
{
  "contract_version": 1,
  "observation_id": "api-football:demo-run:12",
  "fixture_key": {"provider": "api-football", "fixture_id": 900001},
  "competition_season": {"competition_id": 900, "season": 2026},
  "source": {"kind": "fixture_detail", "run_id": "demo-run", "capture_id": 12},
  "available_at_utc": "2026-12-10T20:14:08Z",
  "provider_observed_at_utc": null,
  "period": "SECOND_HALF",
  "raw_clock": {"status": "2H", "elapsed": 59, "extra": null},
  "clock_precision": "minute",
  "score": {"home": 1, "away": 0},
  "teams": {
    "home": {"team_id": 90001, "corners": 0, "yellow_cards": 1, "xg": "0.42"},
    "away": {"team_id": 90002, "corners": null, "yellow_cards": 0, "xg": null}
  },
  "quality_flags": ["MISSING_AWAY_CORNERS", "MISSING_AWAY_XG", "UNKNOWN_PROVIDER_AGE"]
}
```

The example is abbreviated. Actual raw snapshots require the source
checksum and the adapter emits every declared metric with an explicit value
or null. Final totals from
[MatchTeamStatistics](../../../bet_app/apps/matches/models.py#L73) belong to
settlement data. A regulation outcome needs a verified regulation result,
since cumulative statistics may include extra time.

## 3. Derive an as-of context

Use the snapshot availability timestamp as the cutoff. For the initial
demo, try one five-minute window before adding other durations.

1. Require an actual same-half anchor and current observation. Record their
   IDs, clock precision and effective duration. Keep the roadmap's proposed
   ±60-second anchor tolerance for clocks that can support it. Where clocks
   have minute precision, report whole-minute differences and leave exact
   seconds unknown.
2. Require both metric values. Keep an observed zero. A missing value or
   a counter decrease invalidates that metric window and yields a reason.
3. Preserve capture order per fixture. Replaying identical observation IDs
   is idempotent. Out-of-order observations remain auditable and cannot
   replace the latest eligible state. A later correction only becomes
   available from its own observation time.

## 4. Resolve the league policy

| Dimension | Lookup key | States and initial default |
| --- | --- | --- |
| Provider capability | Competition season, provider, metric | SUPPORTED, PARTIAL, UNSUPPORTED, UNKNOWN. Default UNKNOWN. |
| Bookmaker availability | Competition season, bookmaker, market, period | AVAILABLE, LIMITED, UNAVAILABLE, UNKNOWN. Default UNKNOWN. |
| Strategy execution | Competition season, strategy revision, market, optional bookmaker or destination | DISABLED, SHADOW, ACTIVE. Default DISABLED. The demo exercises DISABLED and SHADOW only. |

Track evidence source, observed date, effective range, editor, revision
and notes for each record. The existing season-level
`fixture_statistics_available` flag can help locate coverage evidence.
It cannot establish that a specific metric or bookmaker market is usable.
Availability defaults remain distinct from fixture-specific quotes. Freeze
an exact line and scope in an evaluation when its strategy requires them.

Apply strategy policy first, then provider capability, then actual data
quality. A required UNSUPPORTED metric skips evaluation. PARTIAL or
UNKNOWN can enter an explicitly approved shadow evaluation only when the
required observations are valid. Unknown market availability can remain
research-only. Store the resolved policy revision and reasons with each
decision. Live enablement stays under the current alert settings.

## 5. Emit the replay decision

Emit observation ID, evaluation time, strategy ID and revision, model
revision if applicable, config hash, policy revision, and result
`MATCHED`, `REJECTED` or `SKIPPED` with reasons. Include market scope,
period and exact line when known. Keep probability null until a model is
available. The first demo can exercise this path with an illustrative rule
and an explicit shadow assignment. Signal delivery and benchmark persistence
are later slices.

## 6. Verify and review

| Case | Expected result |
| --- | --- |
| Same input and pinned config replayed twice | Same IDs, ordering and decisions. Derive timestamps from inputs or fixed replay time. |
| Distinct polls with identical bytes | Both observations remain visible. |
| Duplicate attempt or restart | No duplicate normalized observation; interrupted polls remain explicit gaps. |
| Missing away corners alongside reported home zero | Home remains zero; metrics requiring both sides skip with a reason. |
| Halftime, stoppage and extra time | No rolling window across halves; known regulation stoppage stays in its half; extra time is ineligible. |
| Counter correction or late-arriving capture | Affected window is invalidated; historical decisions and latest state remain traceable. |
| Policy defaults and shadow | Unknown capability and bookmaker state are visible; disabled skips; shadow emits research evidence only. |
| Context and outcome leakage | A future context observation or final result never becomes an input to a past decision. |

Review the mapping and timing semantics at G0. After approval, implement
one local replay path using the captures and synthetic cases above. Verify
determinism and compare against the existing corner and card comparators
only where their inputs align. If persistence is needed, propose an
additive change with Django admin access and an explicit rollback before
wiring any production path.
