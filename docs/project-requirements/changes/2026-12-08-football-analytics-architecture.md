# Football analytics architecture P0 inventory

- Date 2026-12-08
- Type feature
- Branch `feature/football-analytics-architecture`
- Status P0 and P0.5 in progress, G0 open, P1 implementation on hold
- [Architecture progress tracker](../../main-architecture/architecture_update_progress.md)

## Requirement and scope

Inventory dependencies, side effects, and existing capture evidence before
introducing a new analytics pipeline. Follow the
[master roadmap](../../main-architecture/football_analytics_platform_master_roadmap_v2_1.md)
and preserve the running corner and yellow-card workflows.

## Offline dependency map

| Area | Repository evidence | Runtime boundary |
| --- | --- | --- |
| Stack | [Dependencies](../../../pyproject.toml), [Celery settings](../../../config/settings/base.py), [production Compose](../../../docker-compose.production.yml), [database image](../../../compose/production/postgres/Dockerfile) | Python 3.13, Django 6.0.3, Celery 5.6.2, django-celery-beat 2.9.0 and psycopg 3.3.3 are declared. Compose points to PostgreSQL 17 and Redis 7.2. Redis is the broker and result backend. Beat schedules are stored in PostgreSQL. Running versions, queue contention, and capacity are unverified. |
| Catalog and fixtures | [Competition scope](../../../bet_app/apps/core_data/models.py), [catalog refresh](../../../bet_app/apps/core_data/football_refresh.py), [fixture import](../../../bet_app/apps/matches/fixture_import.py), [daily fixture refresh](../../../bet_app/apps/matches/fixture_refresh.py) | Enabled competitions and current seasons come from database flags. Fixture import updates match state and can repair missing team membership. The season coverage flag records general fixture statistics availability. |
| Provider client | [fetch](../../../bet_app/apps/core_data/api_football.py:18) | Returns the response list and maps failures to application errors. The caller receives no request trace, raw response envelope, headers, or per-request timestamps. Configured entitlement, refresh behavior, quota headroom, and retry volume require measurement. |
| Live polling | [Beat installer](../../../bet_app/apps/matches/management/commands/monitor_football_corners.py), [worker and lock](../../../bet_app/apps/matches/tasks.py:48), [collector](../../../bet_app/apps/matches/live_match_monitor.py:30) | The installer configures even-minute discovery and odd-minute priority polling; current Beat rows were not queried. The worker uses a PostgreSQL advisory lock. Priority polling batches up to 20 IDs in code. One discovery request can lead to per-fixture fallback requests for events, lineups, team stats, and player stats, plus optional live odds. |
| Analysis and alerts | [Corner forecast](../../../bet_app/apps/matches/corner_forecast.py), [corner market policy](../../../bet_app/apps/matches/corner_markets.py), [yellow-card V3](../../../bet_app/apps/matches/yellow_card_regimes.py:115), [replay](../../../bet_app/apps/matches/yellow_card_replay.py) | Corner analysis runs with live collection. The separate yellow-card task reads saved samples. Corner alerts deduplicate by fixture, scope, target, and version. Yellow-card alerts deduplicate by fixture. Both rules must be included in parity evidence. |
| Delivery and settlement | [Worker tasks](../../../bet_app/apps/matches/tasks.py:72), [Telegram checks](../../../bet_app/apps/matches/telegram_alerts.py:150), [result scoring](../../../bet_app/apps/matches/alert_results.py:21), [statistics import](../../../bet_app/apps/matches/statistics_import.py) | Current delivery uses saved alert/chat attempts, topic routing, freshness checks, and provider-specific pre-send checks. The corner market path can enqueue after commit. A scheduled result report can fetch missing provider statistics and write them. Audit copies must have no Telegram token, task publishing access, or write credentials. |

## Capture inventory

[LiveMatchSample](../../../bet_app/apps/matches/models.py:197) records a database
capture time, elapsed minute, fixture JSON, team/player totals, and forecast
data. Each successful saved sample has its own row. The collector assembles
the fixture JSON from live discovery or a detail response, optional endpoint
fallbacks, and reused lineups. [collect_details](../../../bet_app/apps/matches/live_match_monitor.py:124)
also converts fallback feed errors into an empty list inside the sample path,
with errors reported separately. A sample's timestamp therefore marks
persistence of the assembled observation. Individual component receipt
times, reused-lineup age, raw response envelopes, and failed polls cannot
be reconstructed reliably from the row alone.

[MatchAnalysisSnapshot and LiveCornerMarketSnapshot](../../../bet_app/apps/matches/models.py)
provide derived comparisons and market evidence where present.
[MatchTeamStatistics](../../../bet_app/apps/matches/models.py:71) supports
latest/final totals for settlement. These records are useful for fixture
replay with explicit limitations. They do not establish complete raw capture
or independently timestamped market observations. The repository file scan
found no versioned capture export or manifest. External backups and runtime
row counts, coverage, corrections, and retention remain unverified.

## P0.5 preparation and entry decision

**Disposition: HOLD for live capture.** The offline inventory supports an
isolated export as the first evidence source. Request a sanitized extract
that includes consecutive observations, sparse/failed intervals when
available, and final results for the same fixtures. Keep the existing
capture fields and their provenance labels. Treat missing request timing
as unknown. If the export lacks the timing and raw payloads needed for a
prospective study, use a small separate collector after G0.5 approval.

The first authorized capture should use an isolated, access-controlled
destination and retain one append-only record per request. Include start,
receive, source timestamp when available, endpoint, sanitized parameters,
fixture IDs, HTTP result, unmodified response if licensed, and a checksum.
Keep a separate manifest of failures and gaps. Retain distinct polls even
when payloads are identical. Prove restart recovery, checksum validation,
and bounded requests before expanding scope.

| Entry decision | Evidence still required |
| --- | --- |
| Lawful data use and retention | Confirm which raw and odds data may be stored, where, and for how long. Keep odds collection out of the initial run unless approved separately. |
| Isolation and destination | Name the isolated storage and credentials. Verify database write denial for connected P0, no worker or scheduler access, scoped network access, and capacity for P0.5. |
| Budget and pilot scope | Approve fixture scope, provider identity, and separate hard request, per-minute, and runtime limits that include retries and legacy overlap. The roadmap's 100 requests / 5 per minute / 90 minutes are proposed P0 bounds only. |
| Ownership | Assign the operator who can stop collection and approve the capture scope, retention, and budget. |

## Verification and handoff

Verified repository paths and code references with static inspection.
No connected database, provider, worker, or Telegram access was used.
No runtime settings were changed. The initial offline inventory is complete.
Proceed with G0-entry verification and the scoped export after an isolated
access path is provided. Start live P0.5 capture only after the operator
approves and verifies its independent entry conditions.

### P0.5 first approval

Start with an operator-supplied sanitized export for up to three completed
fixtures. Include fixture identity, competition and season, consecutive
saved observations with their original capture times, and final regulation
totals. Include request timestamps and failed observations only if they
were captured. Exclude credentials, users, Telegram destinations, and
unapproved odds. Label assembled legacy observations separately from raw
provider responses.

Proposed handling is an access-restricted local directory outside Git and
outside the live stack, with seven-day retention subject to operator and
provider approval. The export intake uses zero provider requests and has
no live database, broker, scheduler, or notification access. Verify the
checksum, chronological coverage, and whether final results join to the
sampled fixtures before proposing a prospective collection run. Exact
storage path, source, and permission to retain the export are pending.

The operator approved the first intake step and designated the local
`Bet_P05` directory outside the repository and live stack. Folder access
was restricted to the local owner and verified. The directory was empty
at intake, so no data arrived and the retention clock has not started.
A sanitized export or an independently verified read-only source remains
necessary. Provider request usage remains zero.

### First export verified

Created `p05_export_reader` on the existing local PostgreSQL service for P0.5.
The login uses the existing local Unix socket and has column-level SELECT
grants on five football tables. Verified read-only transactions, absence
of durable write grants, and access to the required capture columns.

Connect from the repository root:

```sh
docker compose -f docker-compose.local.yml exec --user nobody postgres \
  env -i PATH=/usr/local/bin:/usr/bin:/bin \
  psql -X -v ON_ERROR_STOP=1 -U p05_export_reader -d bet_app
```

Use `BEGIN READ ONLY;` before querying, check with
`SHOW transaction_read_only;`, and finish with `ROLLBACK;`.

The sanitized legacy export and checksum manifest are in the approved
`/Users/ziltoidian/Dev/Projects/Bet_P05` directory with owner-only file
permissions. Verified three finished league fixtures and 129 saved samples
with zero provider calls. The manifest records the agreed seven-day retention
deadline. Cleanup is manual.

These saved observations lack raw HTTP responses, first-receipt provenance,
and failed-poll evidence. Prospective collection remains gated on G0.5.

### G0.5 operator authorization

The operator approved proceeding with prospective live collection. Entry
remains pending confirmation of API-Football terms for raw response
retention, approval of the live pilot scope and hard limits, and verification
of collector isolation and spare quota. The previously approved retention
and destination applied to the sanitized legacy export.

The proposed pilot covers one fixture in one active league, with
API-Football fixture statistics only. Use the owner-only local Bet_P05
directory with seven-day retention, subject to provider terms. The directory
mode was verified as 0700 with 34 GiB available on its filesystem. Use
a separate collector with no production write or notification access.

Proposed limits are 30 requests total including retries, one request per
minute, 60 minutes of runtime, and 100 MiB of pilot storage. Reduce request
limits if verified spare quota after legacy usage is lower. Stop at any
limit. The operator owns the decision to halt collection. No live collection
was started.

The operator accepted the proposed API-Football limits. Actual spare quota
after legacy usage still needs verification. API-Football's public terms
and caching documentation were reviewed. They discuss caching and
third-party rights, but do not explicitly address seven-day raw retention
for this pilot. Confirmation for that use is still pending.

The read-only pilot fixture lookup reached PostgreSQL and was denied on
competition access. The reader retains its export-only grants. A pilot
fixture can be selected from Django admin using existing access. No
provider calls or live collection occurred.

The operator approved seven-day local retention for the raw fixture
statistics pilot. A read-only check verified the export login's column
grants. A second query used those grants to find scheduled candidates.
La Liga fixture `1570410` was listed for December 9, 2026 at 13:00
Mexico City time. Confirm the competition's active flag before selecting
the fixture. The export login cannot read that flag.

Pilot launch still requires verification of spare quota and an isolated
collector that enforces the approved limits and retention. No provider
calls were made.

### Standalone pilot collector

Prepare a single-fixture command with no Django runtime dependencies.
Verify that each request has a durable start record, approved limits are
enforced, raw responses can be checked against their hashes, and rerunning
the same fixture cannot restart the request budget. Test offline before
providing a live invocation.

The collector is implemented in [scripts/capture_p05.py](../../../scripts/capture_p05.py).
It uses only the Python standard library and its only network destination is
the API-Football fixture statistics endpoint. It disables redirects and
proxies, requires an explicit fixture ID and quota budget, and reads only
the API key from the environment. It needs no Django service or credentials
for PostgreSQL, Redis, or Telegram.

Before launch, confirm the candidate is scheduled and belongs to a league
enabled in Django admin. Check current account quota and minute headroom
alongside legacy traffic. Set the daily reserve to the expected remaining
legacy usage plus operating margin. Provide only `API_FOOTBALL_KEY` to the
standalone process. Start during the selected fixture:

```sh
.venv/bin/python scripts/capture_p05.py \
  --fixture-id "$fixture_id" \
  --requests "$pilot_budget" \
  --daily-remaining "$verified_daily_remaining" \
  --reserve-daily "$legacy_daily_reserve"
```

The command attempts at most 30 polls, at least 60 seconds apart, and
stops after at most 60 minutes. It stops early on a failed poll, missing
quota headers, exhausted minute allowance, or the daily reserve boundary.
The 100 MiB ceiling includes manifest and response files. It writes to
`Bet_P05/live-pilot`, records attempt start before network access, and
saves response bytes with SHA-256 hashes and UTC timestamps. The existing
pilot directory blocks a second launch, including after interruption.
Review start rows without results as gaps. Stop with Ctrl-C. Remove the
pilot folder by the expiry in the manifest after reviewing it. Expiry
cleanup is manual.

Ruff and offline checks passed for exact response preservation, checksum,
distinct poll records, request cap, daily reserve stop, network failure
logging and repeat launch refusal. Live quota, selected fixture eligibility,
and actual provider response headers remain unverified. No live requests
were sent and no collector was scheduled.

### Scheduled pilot

The operator confirmed fixture `1570410` and its active La Liga competition.
The API-Football status endpoint returned 103 daily requests used out of
300,000 and 1,198 minute requests remaining out of 1,200 at preflight.
The pilot preserves a 60,000-request daily reserve and stops on low quota
during capture. One status request was made and no fixture-statistics
request was made during setup.

Loaded the local macOS LaunchAgent `local.bet-app.p05-fixture-1570410`
for December 9, 2026 at 13:00 Mexico City time. It allows launch only
within ten minutes of the approved kickoff and passes only the provider
key to the collector. The Mac must be awake with the user session loaded
during that window. The capture remains unverified until the runtime
manifest exists. Unload the agent with
`launchctl bootout gui/$(id -u)/local.bet-app.p05-fixture-1570410`.

## P0 offline replay readiness

Measured the existing sanitized legacy export while the prospective pilot
was pending. Measurements describe saved observations from one fixture
per league. Gaps include halftime where applicable and do not identify
failed polls or provider delay.

| League | Saved rows | First half / halftime / second half | Observed minutes | Median gap | Largest gap |
| --- | ---: | --- | --- | ---: | ---: |
| Liga MX | 18 | 15 / 0 / 3 | 2–61 | 120.1 s | 2,280.1 s |
| Liga Profesional Argentina | 51 | 28 / 9 / 14 | 1–88 | 120.0 s | 1,055.9 s |
| Major League Soccer | 60 | 25 / 8 / 27 | 2–90 | 120.0 s | 121.4 s |

Of 112 regulation-period rows, 111 have both teams' yellow-card and
shots-on-target counts. Only 92 have both teams' corner counts. One row
has no team statistics. Preserve missing values for each metric. The
export's metric whitelist omitted xG and inside-box shots, so these
results cannot establish their provider coverage. These three fixtures
can exercise replay and settlement logic, but cannot estimate league
coverage, forecast skill, provider freshness, or alert lead time.

### Draft replay acceptance for G0 review

- Inventory the existing [corner comparison](../../../bet_app/apps/matches/management/commands/compare_corner_forecasts.py)
  and [yellow-card replay](../../../bet_app/apps/matches/yellow_card_replay.py)
  as legacy comparators. Verify their input selection before using their
  reports as evidence of a new model's performance.
- Use the roadmap's five-minute slots from 10′ through 85′. Bind the
  first valid same-period observation within 120 seconds after the slot
  when elapsed precision supports that check. Mark unresolved timing as
  unknown and report it separately from observed misses. Never convert an
  integer elapsed minute into an exact provider timestamp.
- Use identical fixture, observation, regulation market, frozen line,
  and outcome for paired comparisons. Keep skipped and missed slots in
  the coverage denominator. Require both same-half window endpoints and
  reject windows with missing or decreasing required counters.
- For dry-run fixtures, check repeatability, missing team statistics,
  halftime boundaries, an observation gap longer than slot tolerance,
  and regulation settlement. Treat the three exported fixtures as
  development examples and exclude them from any untouched holdout.
- Use chronological fixture-grouped splits for later validation. Report
  paired Brier score, log loss, calibration, and coverage by league and
  market. The roadmap's proposed primary improvement is 0.01 absolute
  paired Brier score with an adjusted 95% interval excluding zero. This
  is a preregistration draft pending owner and statistical review.

The offline replay-readiness check is complete. G0 still needs independent
timing evidence, bounded tests of batch freshness, deployment measurements,
and owner review before P1 implementation. This check used no provider
requests, database connection, worker or Telegram access.

### Legacy comparator input audit

| Path | Fixture and outcome | Observation and score | Benchmark use |
| --- | --- | --- | --- |
| [Corner compare](../../../bet_app/apps/matches/management/commands/compare_corner_forecasts.py) | Finished provider `FT` since the kickoff cutoff. Uses each side with a final corner count. Pre-match MAE requires both stored estimates captured before kickoff. Live settlement is team total ≥5 corners. | Picks the closest eligible minute to 60 within 55–65 per side, with ties resolved by earlier capture then row ID. Both forecasts must be on the same row with identical current corner counts below five and threshold five. Reports paired Brier and 65% threshold hits. | Valid paired diagnostic for its selected cohort. It can look back before minute 60, does not query the sample phase, and omits unpaired sides from scoring. Keep it separate from fixed-slot coverage and benchmark scoring. |
| [Yellow-card legacy replay](../../../bet_app/apps/matches/management/commands/analyze_football_yellow_cards.py) | Finished provider `FT`, both final side counts required. Uses combined cards ≥ target. | Reads minutes 60–85 in capture order, with the forecast helper checking second-half eligibility. Scores first probability per fixture and target, plus first qualifying alert. | Descriptive legacy report. Coverage depends on which fixture-targets produce forecasts. |
| [Yellow-card regime comparison](../../../bet_app/apps/matches/yellow_card_replay.py) | Same regulation outcome. Includes fixtures with a saved row in minutes 50–85 before applying row-level eligibility. | Reads second-half rows in capture order, building history from minute 45 and evaluating from minute 50. Both side counts are required. Legacy, V2, V3 and Dual can select different first rows and targets; early regime alerts use 70%, otherwise 65%. | Useful for gate counts, trigger timing and exploratory hit rates. Brier scores use variant-specific rows and targets, so the summary cannot rank variants as a paired benchmark. |

The yellow-card historical baseline selects up to 20 same-season matches
with kickoff at least three hours earlier. It reads the currently stored
final totals, so replay cannot prove when those totals or later corrections
first became available. Preserve the baseline fixture IDs and exact values
for parity, and require as-of provenance for a prospective benchmark.
The replay follows stored observations, while live V3 selects the newest
sample and persists deduplicated alerts. Delivery parity also needs
historical freshness, cooldown, deduplication, and destination state.

For the future offline comparison, evaluate both versions against shared
fixture, observation, market line and settlement keys. Report paired
accuracy alongside eligibility, missingness and per-variant trigger
timing. The sanitized export omitted the stored corner probability
fields and cannot reproduce that command's historical scores.

Eight focused existing tests passed with a clean environment, in-memory
SQLite and migrations disabled. The initial SQLite run with migrations
enabled failed on the PostgreSQL-specific sites sequence migration.
Verification covers comparator and regime behavior, with no PostgreSQL
integration run or live service access. No comparator code was changed.

### December 9 pilot evidence and continuation decision

The La Liga fixture `1570410` pilot made 30 statistics requests between
13:00:03 and 13:29:07 Mexico City time. It stopped at the approved request
budget. Verified contiguous attempt IDs, 30 HTTP 200 responses, two team
blocks per response, matching fixture IDs, all 30 SHA-256 hashes, ordered
UTC timestamps and owner-only artifact permissions. The 30 captures
contain 17 distinct payloads and occupy 57,226 bytes including the manifest.
Request starts were 60.021–60.189 seconds apart. Request-to-body-complete
duration had a median of 0.306 seconds and a maximum of 0.786 seconds.
Minimum reported quota remaining was 298,440 daily and 1,178 per minute.

Both teams reported corners, yellow cards, shots on target, total shots,
inside-box shots and xG in every response. Corner counters changed once and
yellow-card counters twice across the observed team series. xG was a string
in every response and never changed. Identical responses and unchanged xG
do not establish staleness. The collector records `received_at` at response
headers and `finished_at` after reading the body. Neither indicates when
the provider observed an event.

**Disposition: first capture verified. G0.5 continuation evidence remains
incomplete.** This run covers about 29 minutes and the endpoint response
contains no match clock, score, final totals, or provider observation time.
There was no independent event timing or market observation. The existing
runner blocks repeat launch using the output directory. Restart recovery was
not exercised in this live pilot.

Next offline step: define a reproducible poll-to-fixture timeline extraction
with explicit timing precision, separate observed counter changes from
cross-feed reconciliation, and retain unmatched records. Identify a
timestamped fixture feed or saved legacy observations that can supply
period, score and final result. A follow-up live timing run should pair
the statistics with that context and independently timestamped events.
Any additional provider requests or longer observation window need a
separate approved budget. Retain the raw files locally until expiry on
December 16 at 13:00 Mexico City time, with manual cleanup.

Verification ran from the current Telegram layout worktree without changing
branches or editing its application files. No provider calls were made.

### Offline timeline verification

[scripts/build_p05_timeline.py](../../../scripts/build_p05_timeline.py)
reads the capture manifest offline, checks each successful body's checksum
and fixture ID, and emits one row per request attempt. It preserves
incomplete and failed attempts. Provider statistics retain null values
and their original numeric or text representation. Optional context is
the legacy export shape with fixture ID and saved observations containing
sample ID, capture timestamp, phase, integer elapsed minute and score.
The command accepts that context as JSON via `--context FILE` or
`--context -`. It aligns to the newest same-fixture legacy observation
at or before body completion, with a 120-second maximum age. Captured
scores and clocks approximate context. They do not timestamp statistical
changes. Final results are emitted separately from the per-poll rows.

Generated `Bet_P05/live-pilot-timeline.json` with owner-only permissions
and the same expiry as the raw capture. Read legacy observations for
fixture 1570410 and the pilot time window using `p05_export_reader` in a
read-only transaction. Of 30 captured polls, 28 joined to prior context
and two had no prior observation. Final regulation score was 0–5.
Final corner and card counts were unavailable in the queried final
statistics rows. No provider calls were made.

Ruff and offline execution passed. Direct checks covered future-context
exclusion, acceptance at exactly 120 seconds, stale rejection beyond
120 seconds, and all 30 real capture rows. The next measurement requires
independently timed on-field events and final corner/card totals. No
application files were changed on the Telegram layout branch.

### Full-match capture preparation

[scripts/capture_p05_matches.py](../../../scripts/capture_p05_matches.py)
previews today's fixtures offline. Run from the repository root with one
`--fixture ID@ISO_DATETIME_WITH_OFFSET` per fixture, up to three:

```sh
.venv/bin/python -m scripts.capture_p05_matches \
  --fixture 123@2026-12-10T13:00:00-06:00
```

Add `--live --requests APPROVED_CAP --daily-remaining VERIFIED_REMAINING
--reserve-daily LEGACY_RESERVE` and supply the provider key in the process
environment for capture. Start before the first pre-kickoff window. The
window opens three minutes before kickoff and lasts at most 135 minutes
per fixture. Poll spacing is at least 60 seconds per fixture, with no
retries. Proposed request caps are 135 per fixture and 405 for three.
The collector uses the fixture detail response to obtain status, clock,
score and statistics together. If the detail response never supplies final
statistics, the fixture ends at its time or request cap. No extra endpoint
calls are made to reconcile missing statistics. Stop early at confirmed
FT with both sides' final corner and card counts, or other terminal status.

Captures use the existing request and checksum code, an owner-only daily
directory, a 100 MiB storage cap and seven-day manifest expiry. The original
statistics-only timeline reader still expects the original capture format.
Full-match manifest reconciliation remains a follow-up after capture.

For independent timing evidence, record fixture ID, event type, team,
period, observed UTC, match clock when visible, reference source and known
broadcast delay or uncertainty. Record observed events as they happen.
Fixture data alone cannot supply that reference.

Offline preview, Ruff and mocked fixture polling passed. The tests covered
multiple fixtures, terminal status, and FT with missing final statistics.
No provider calls were made and no jobs were scheduled. Live launch awaits
fixture IDs, kickoff times, the approved total cap and fresh quota
headroom. No Telegram layout application files changed.

### Full-match capture scheduling

The operator selected three fixtures and approved the API request budget.
Read-only fixture lookup and offline previews confirmed the following in
Mexico City time:

| Date | Fixture | Competition | Kickoff | First poll due |
| --- | --- | --- | --- | --- |
| Dec 10 | 1636214 | UEFA Europa League | 11:45 | 11:42 |
| Dec 10 | 1636394 | UEFA Europa Conference League | 14:00 | 13:57 |
| Dec 11 | 1563324 | Championship | 14:00 | 13:57 |

Installed and verified both owner-only launch agents. The December 10 job
loads at 11:37 and the December 11 job loads at 13:52. Each checks current
quota once before invoking the collector. The respective poll caps are
270 and 135, plus one status request per day. The planned quota and
retention guardrails remain in place. Capture output goes to the dated
`Bet_P05/full-match-YYYY-MM-DD` directories.

The agents require an awake Mac with the user session loaded across each
run. The launcher will skip a start after the first pre-kickoff window.
Verify the dated manifests and per-fixture terminal state after each run.
Independent event observations are still required for provider delay.
No requests were sent during scheduler setup.

### P1 offline demo contract draft

Mapped the first offline replay slice in
[P1 offline demo contracts](../../main-architecture/P1/p1_offline_demo_contracts.md).
The walkthrough covers fixture identity, source provenance, clock and
statistics normalization, as-of context, the three independent policy
dimensions, decision output, and acceptance cases. The first demo uses
a five-minute window and a synthetic shadow assignment. G0 review is
pending. This was a documentation change on the current worktree, with
no migrations or application changes.

### G0 batch, market and deployment feasibility

**Batch and quota.** [API-Football's documentation](https://www.api-football.com/documentation-v3)
documents up to 20 hyphen-separated IDs on `/fixtures?ids=`. The
[provider quota guide](https://www.api-football.com/news/post/how-to-optimize-api-sports-calls-and-quota-usage)
describes bundled events, lineups, team statistics and players where
available. The existing priority monitor already uses batches of 20.
Missing fields may cause per-fixture fallback requests and odds calls, so
the batch request count alone understates legacy consumption. The
300,000/day and 1,200/min plan limits were verified at the earlier pilot
preflight. Peak legacy consumption and spare quota still need a matchday
measurement.

Proposed paired diagnostic for approval: two concurrently live fixtures,
five rounds at least one minute apart. Each round makes one batched detail
request and one standalone statistics request per fixture, with no retries.
Use at most 16 requests including quota preflight. Record UTC request times,
returned fixture IDs, status, clock, score, events, metric values, missing
fields and quota headers. Compare counters with their actual request
offsets. Require at least one observed counter change before judging
relative freshness. If neither fixture changes, mark freshness
inconclusive. Verify the 20-ID limit in documentation for now and defer
peak-size performance claims until measured. The scheduled full-match
runs use one fixture per request, so their evidence does not measure batch
freshness. No new requests were sent in this audit.

**Market.** [Caliente's football rules](https://www.caliente.mx/mas/ayuda/reglas-de-apuestas/futbol/)
define separate card counts and booking points. The published total-cards
market weights a straight red as two cards, so the legacy yellow-only
forecast cannot be scored against that market directly. Rules document
settlement terms. Live availability for individual fixtures is still
unknown. During an authorized manual observation, record UTC, bookmaker,
fixture, exact market label, team or match scope, period, line, decimal
price for each visible side, state, and rules reference. Record open,
suspended, or unknown explicitly. Observe before kickoff and around an
event to measure time until the line changes or reopens. No odds were
collected.

**Local deployment snapshot.** The Mac has 8 GiB RAM and eight logical
CPUs. The capture filesystem had 32 GiB free. The Docker VM reported a
3.825 GiB memory limit. The Celery worker used 752 MiB at the snapshot,
the largest of the five sampled services. PostgreSQL 17.12 reported an
84 MB database and two connections against a 100-connection configured
maximum. Redis reported no explicit maxmemory, noeviction, snapshot
persistence and AOF disabled. Last snapshot status was OK. This was a
point-in-time observation. Target-host capacity, peak queue delay and
memory, PostgreSQL backup restore, and Redis recovery remain unverified.
No runtime configuration was changed.

### Batch diagnostic prepared

[scripts/run_p05_batch_diagnostic.py](../../../scripts/run_p05_batch_diagnostic.py)
previews a two-fixture diagnostic without network access. Run
`.venv/bin/python -m scripts.run_p05_batch_diagnostic FIXTURE_A FIXTURE_B`
for the preview. After approval, add `--live` and supply only
`API_FOOTBALL_KEY` to the process environment when both fixtures are in
regulation play. Select an overlap with at least five minutes left in
the half to reduce halftime interruptions.

The diagnostic preserves raw fixture and standalone statistics responses
with checksums and local request times. It emits per-fixture comparison
rows with clock, score, event count and corner/card counters. Missing
values and zero remain distinct. It stops on a low quota, a request
failure or a first batch without both fixtures in play. Caps are one
quota check, five rounds of three data requests, and seven minutes of
runtime. A one-run-per-UTC-day output folder in Bet_P05 prevents a
restart from resetting the cap. Cleanup at seven days is manual.

Ruff, offline preview and mocked runs passed. The successful run made
exactly 16 simulated requests and produced 10 comparisons. A pre-match
run stopped after the status check and first batch. Neither the provider
key nor private account status data appeared in output. No external
requests or scheduler changes were made.

### Live batch diagnostic result

Completed five rounds for fixtures 1636214 and 1636441, spanning provider
minutes 10–14 in the first half. Verified all 15 data response hashes and
10 paired rows. The run made 16 requests including quota preflight.
Standalone requests began within 1.199 seconds of their batch request.
All paired corner and yellow-card values agreed where reported. Fixture
1636441 omitted corner counts in both feeds. Neither fixture showed a
change in these counters during the comparison. Batch shape and clock
progression were verified, and relative counter freshness remains
inconclusive. Minimum quota headers were 299,284 daily and 1,159 per
minute. The owner-only raw evidence and seven-day expiry are in
`Bet_P05/batch-diagnostic-2026-12-10`.

Read-only diagnosis verified the Matches admin discrepancy. At 11:52
Mexico City time fixture 1636214 was still stored as scheduled/NS on
Match while its latest LiveMatchSample and standalone capture both
reported 1H, minute 7. MatchAdmin displays and filters the imported
Match fields. The live monitor writes sample rows without updating those
fields. The daily fixture refresh imports provider status at 23:00
Mexico City time when installed. No scheduler or admin code was changed.

### P0 remaining evidence and first matchday checkpoint

At 12:09 Mexico City time on December 10, verified all 28 response hashes
and HTTP 200 statuses present in the active full-match capture. Fixture
1636214 had four pre-start and 24 first-half responses. Across 48
first-half team observations, 46 reported corners, yellow cards and shots
on target, 44 reported xG, and 40 reported inside-box shots. One corner
counter changed in the observed series, outside the earlier paired batch
window. This partial run does not establish league-wide coverage.

Daily quota remaining moved from 299,558 to 299,045 across the 27-minute
window. That is a 513-request drop in shared account headroom. The
window included the full-match collector, the paired diagnostic and
legacy activity. Treat it as observed overlap, not a measured peak or
endpoint attribution. Matchday continuation work:

| Work | Input needed | Check to complete |
| --- | --- | --- |
| Coverage and period handling | Completed full-match manifests | Verify final status and totals, hashes, per-metric two-side coverage, gaps, score/clock progression and corrections. Keep results scoped by competition and season. |
| Peak quota and fallback cost | Representative busy window plus aggregate usage by minute and endpoint where available | Compare quota deltas with the diagnostic manifest, capture request counts and any provider dashboard breakdown. Leave unclassified traffic explicit. |
| Batch freshness | Two overlapping live fixtures and an approved paired run during an eventful window | Compare first visible counter changes with actual request offsets. Preserve inconclusive outcomes when no changes are observed. |
| Provider delay | Independently timed on-field observations for 3–5 fixtures | Pair the event reference with the last poll without the change and the first poll with it. Report an interval and reference uncertainty. |
| Market feasibility | Authorized manual observations with exact book, fixture, market, period, scope, line, prices, open/suspended state and UTC | Determine whether markets are offered and whether usable lines remain after updates. Keep weighted total cards separate from yellow-only outcomes. |
| Deployment and recovery | Target host, owner and an isolated restore destination | Measure peak worker delay, memory, DB contention and disk growth. Verify PostgreSQL restore, Redis recovery and recovery of scheduled collection. |

Event log columns for the operator: fixture ID, team, event type, match
minute and period, observed UTC, reference and uncertainty. Market
observations can share the fixture and timestamp even when no quote is
visible. Record that state instead of inferring a line or price.

### Manual observation guide

Prepared the [P0 manual observation guide](../../main-architecture/P0/p0_manual_observation_guide.md)
with separate event and market CSV headers, timing and uncertainty rules,
and a shared fixture and event ID. The guide is complete. Independent event
and market evidence remain open until observations are collected and reviewed.

The operator selected UEFA Europa League fixture `1636237` for
independent event observations on December 10. A read-only lookup
confirmed the 14:00 Mexico City kickoff. No legacy live sample existed
at the 12:58 pre-kickoff check. Verify saved observations after kickoff
before pairing reference events. The afternoon market fixture and
bookmaker are pending operator selection. The observation assignments
are in the manual guide. No provider requests or capture schedule
changes were made.

### Manual observation review

Reviewed both local workbooks without edits. For independent fixture
1636237, interpreted the goal rows' 2:xx and 3:xx time-only cells as
14:xx and 15:xx Mexico City time on December 10 based on kickoff and
row order. The workbook has 34 rows, including five goals and seven
corners, with no manually logged card events. A read-only query paired
all five goals with the corresponding saved score increase.

| Event | Stream observed | Last saved score before → first saved score after | Saved transition relative to stream |
| --- | --- | --- | --- |
| E04 | 14:08:12 | 14:06:04 → 14:08:04 | −128 to −8 s |
| E09 | 14:18:22 | 14:17:01 → 14:18:07 | −81 to −15 s |
| E20 | 14:41:38 | 14:40:06 → 14:42:06 | −92 to +28 s |
| E21 | 15:05:15 | 15:04:06 → 15:05:02 | −69 to −13 s |
| E28 | 15:24:53 | 15:24:06 → 15:26:07 | −47 to +74 s |

These are brackets from legacy sample persistence times. Three goals
were already present in a saved observation before they were seen on the
stream. The logged 105-second reference delay is unverified and was
excluded from the calculation. Rows E18 and E30 have inconsistent wall
times. Several corner increments were absent from the manual notes,
one saved counter decreased, and early stats were intermittently
missing. Use corners for exploratory alignment without claiming
individual delay estimates from this sample.

Market fixture 1636394 has 23 populated observations, including open
corners and total-cards quotes. The first row uses decimal odds and the
other populated rows use American notation in decimal-labeled columns.
Live observation cells primarily contain match-clock positions or
halftime labels instead of dated wall-clock timestamps. The sheet has
one closed observation, on an AA market, and no reliable timestamped
same-line suspension/reopening sequence. Preserve it as descriptive
market-availability evidence. A short new timed sequence on an exact
market is needed for actionable lead-time analysis. The full-match
capture exists for this fixture, but cannot supply the missing bookmaker
wall times. No provider calls were made.

The operator selected Liga MX fixture `1654580` as the next independent
event observation. Read-only lookup confirmed December 10 kickoff at
20:00 Mexico City time and zero saved samples before kickoff. The manual
guide records the assignment and the operator's December 11–12 market
observation window. No extra provider capture was scheduled.

### Second independent event review

Fixture 1654580 has 41 manual rows and 63 saved API observations.
Paired all three goals and four logged yellow cards using score and team
counter transitions. The saved goal transition brackets relative to
broadcast sighting were −50 to +70 seconds (E07), −110 to +11 seconds
(E28), and −118 to +1 second (E35), rounded to seconds. All three
brackets span the sighting. Seven of nine manual corner entries have
plausible individual counter matches. E09 and E10 fall into one polling
window with only one Cruz Azul increment, so they remain ambiguous.
The API also recorded corner and card changes without manual entries.

Treat logged delay values as relative observations across sources. The
PlayDoIt comparisons do not establish offset from on-field time. Preserve
the TUDN to TV Azteca source switch. E13 has an inconsistent match clock,
E14 has no usable wall time, E31 and E32 are out of timestamp order, and
E37 has an anomalous hour. Leave these timing fields as recorded and
exclude them from timing estimates unless confirmed. The last saved
sample still showed 2H, so it does not establish final settlement.

Keep this as the second independent match toward the P0 target of 3–5.
The workbook was read without changes. No provider calls were made.

### December 12 manual logs and local database audit

Reviewed both saved workbooks. Fixture 1570489 has 45 independent rows
including six goals, six corners and four yellow cards. One shot has
unknown wall time. Fixture 1570484 has 30 rows including two goals, nine
corners and one yellow card. The recorded source differences use
PlayDoIt versus Movistar and Sofascore versus DAZN, respectively. They
do not establish on-field-to-source delay.

The local Docker project had no running Bet App containers. Audited a
temporary, network-isolated PostgreSQL copy with the original Compose
volume mounted read-only. Both fixtures exist as NS with no saved goals
or live samples. The latest live sample across the local database is
December 12 at 09:14:07 Mexico City, before the fixtures' scheduled
11:30 and 14:00 kickoffs. Neither fixture is listed in the local pilot
manifests. This establishes a local capture gap. The deployed database
and the reason collection stopped were not checked. No observations
were backfilled and no app services were started.

The market worksheet for 1570489 contains 39 rows, including 33 market
rows and six goal markers. The market rows contain 31 open observations,
one closed and one without a state. The closed corner line was 7.5 at
displayed match clock 15:11. At 20:16 an open 6.5 line was recorded, and
7.5 appeared open again at 37:16. These are sparse match-clock sightings
without wall times or confirmed continuous market identity. They
establish visibility and a recorded closure, with closure duration and
API-to-market timing still unknown. Prices are American odds despite
the spreadsheet's decimal column labels.

Keep the two independent logs. Four fixtures now have manual event logs,
of which two can be paired with verified saved samples so far. The two
December 12 fixtures need deployed read-only historical samples before
provider-side timing can be calculated. No provider calls were made and
the workbooks were unchanged.

### Roadmap v2.3 review

[v2.2](../../main-architecture/Football_Analytics_Master_Roadmap_v2.2.md)
proposed shared tactical scenarios. [v2.3](../../main-architecture/Football_Analytics_Master_Roadmap_v2.3.md)
sets the post-review boundaries in §15. Updated the tracker to carry
forward P0 evidence and capture the new scenario audit and P1 acceptance
work. P1 remains conditional on P0 review. No application, database or
provider changes were made.

### P0 v2.3 remaining checks

Added the [remaining audit checks](../../main-architecture/P0/p0_v2_3_remaining_checks.md)
with repository evidence, production extract requirements and G0 review
inputs. Verified 241 saved full-match response hashes. Both December 10
fixtures reached FT with corner and yellow-card counts for both sides.
The December 11 Championship run recorded a URLError on attempt 11 and
ended in first half. Updated the progress tracker to preserve that gap.
No provider calls, production queries or application changes were made.

### Production restore and December 12 reconciliation

Restored the verified production snapshot into a separate local
PostgreSQL container and validated all 43 listed table counts.
The [P0 evidence review](../../main-architecture/P0/p0_december_12_production_reconciliation.md)
records 138 saved observations and eight matched goals for the two
December 12 fixtures, plus market timing limitations. The prior local
capture gap still applies to the old development database. The snapshot
directory is excluded from Git. No live services or workbooks changed.

### P1 offline observation normalization

Implemented the owner-requested [fixture-detail normalization slice](../../main-architecture/P1/p1_observation_normalization.md).
The pure adapter and offline CLI preserve timestamps, source hashes,
minute precision, team metrics, missing values and failed attempts.
Ruff and real-capture replay checks passed for 241 normalized
observations and one network gap. The same inputs produced identical
output in repeat runs. The change leaves live integration and broader
gate approval pending.

### P1 deterministic replay and rolling windows

Implemented the [offline replay and rolling windows](../../main-architecture/P1/p1_deterministic_replay.md)
over normalized inputs. The trace orders captures deterministically and
preserves gaps and late observations. The 5/10/15/30 minute windows use
actual same-half integer-minute anchors and mark metric corrections and
missing endpoints. Verified 241 observations and one gap across two
captures, stable output under reordered inputs, and synthetic boundary
cases. No live integration was added.

### P1 synthetic scenario test draft

Added the [shared-scenario acceptance draft](../../main-architecture/P1/p1_synthetic_scenario_test.md)
for TRAILING_FAVORITE, shared goal/corner consumption, missing evidence,
duplicates, late observations, corrections and frozen-context purity.
The draft builds on the current offline normalization and replay.
Scenario evaluation and test execution remain to be implemented.
