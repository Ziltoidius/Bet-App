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

### December 23 snapshot for local admin

Restored `db_dumps/bet_app-20261223T041947Z.dump` into the separate
database `bet_app_snapshot_20261223` on local PostgreSQL using
`pg_restore --no-owner --no-acl --exit-on-error --single-transaction`.
The restore contained 1,133 matches and 30,695 live samples. Disabled
eight periodic tasks in the restored copy. Updated the ignored local
PostgreSQL environment file's database name. Started only PostgreSQL
and Django, with no background workers. Django reported no pending
migrations and the admin login route returned HTTP 200.

Rollback uses the original `POSTGRES_DB=bet_app` value in
`.envs/.local/.postgres` and recreates the Django container with
`docker compose -f docker-compose.local.yml up -d --no-deps django`.
The original database remains available. Use the restored database
for fixture identification and the remaining P0 observation review.

### P0 closeout for offline P1

The owner requested P0 completion after collecting four manual market
logs. The [closeout](../../main-architecture/P0/p0_v2_3_closure.md)
reconciles 102 market observations across four fixtures, including
40 December 17 wall-clock checks with prior API samples within
120 seconds. The [capability matrix](../../main-architecture/P0/p0_v2_3_capability_matrix.md)
reconciles all 30,695 sample rows by league, season, phase, statistic
and observed corner quote scope. Recorded conditional GO for offline
P1 contracts, with remaining live feasibility and P0.5 checks tracked
explicitly. No provider calls or production writes were made.

### Shared strategy catalogue review

Reviewed the [catalogue integration proposal](../../main-architecture/P1/p1_shared_strategy_catalogue_review.md)
against v2.3 and the existing offline contracts. Added explicit favorite
states, source cutoff, stale-score and nested immutability checks to the
S01 synthetic draft. Identified missing fouls and blocked-shot mappings
and additional segment requirements for later scenarios. No application
changes were made.

### P1 scenario and legacy preparation

Implemented explicit favorite evidence states, immutable as-of context,
shared TRAILING_FAVORITE and two synthetic consumers. Added fouls and
blocked shots to normalization/replay and a legacy adapter. Eighteen
focused tests passed. The four manually observed fixtures in the
restored snapshot provided 274 replayable observations and 148
same-half ten-minute windows. Documented the catalogue research
threshold counts and existing strategy parity boundaries in the
[P1 preparation record](../../main-architecture/P1/p1_shared_scenario_and_legacy_preparation.md).
G1 review remains pending.

### G1 review

The full matches suite passed all 55 tests against a dedicated local
PostgreSQL test database. The initial SQLite run had two errors from
unsupported advisory-lock functions. Further synthetic checks passed
for deterministic replay, all four window lengths, and fixed-context
purity. The [G1 review](../../main-architecture/P1/p1_g1_review.md)
records HOLD because a first-half 47-minute observation with absent
extra can anchor a regulation rolling window. No such rows were found
in the restored snapshot. The next action is a narrow clock-boundary
correction and regression proof. No product code changed in review.

### G1 period-clock correction

Bounded regulation window eligibility by absolute half minutes.
Out-of-range observations retain their raw clock and an explicit
replay status without advancing accepted history. Known stoppage,
extra time and shootouts remain visible with ineligible windows.
Added 19 regression cases. The focused run passed 29 tests and the
full matches suite passed 74 with PostgreSQL migrations enabled.
Ruff and diff checks passed. The
[G1 technical review](../../main-architecture/P1/p1_g1_review.md#clock-correction-and-gate-rerun)
records PASS for offline P1.

### P2 initial baseline and benchmark slots

Started offline P2 after the documented G1 clock correction. Added the
versioned historical expectation fit, Model A Poisson full-time
half-point predictions, explicit regulation settlement and deterministic
benchmark slots. The [P2 record](../../main-architecture/P2/p2_goal_baseline_a_and_benchmark_slots.md)
describes conservative minute-resolution slot tolerance, prototype
history shrinkage and the first four-fixture read-only research run.
Of 64 slots, 63 bound and 31 yielded settled Model A predictions.
Model B and paired benchmark evaluation remain pending for G2.

Verification passed for the offline command, 46 focused tests and
the complete 91-test PostgreSQL matches suite. Ruff checks passed.

## December 22 admin demo and Telegram pause

Feature continuation on `feature/football-analytics-architecture`, complete.
Staff with live sample access should be able to inspect the shared S01
demo and replay saved observations with visible reasons and simulated
alerts. Plan the first corner and yellow-card strategies. Disable local Telegram
delivery including queued work while preserving match capture and audit
history. Verify dashboard access, replay, local outbound suppression and local
schedule state. The owner confirmed production delivery must continue.

### Implementation and verification

[Live sample admin](../../../bet_app/apps/matches/admin.py) links to
`matches/livematchsample/demo/` under the configured admin prefix.
Staff need sample view or change permission. The [dashboard](../../../bet_app/apps/matches/demo_dashboard.py)
reconstructs the timeline on request from stored samples or the synthetic
54′–60′ sequence. Saved fixtures default to unknown favorite. A manual
choice simulates pre-kickoff evidence. Match identity and kickoff fill
missing fixture metadata. Each accepted observation feeds both versioned
demo consumers. No migration, stored run, network call or dispatch is required.
See the [first corner and yellow-card plan](../../main-architecture/P1/corner_and_yellow_card_catalogue.md)
for post-G2 research.

Local settings disable Telegram delivery and market enqueue. The shared
default preserves production behavior. Restart local processes to load
changes. Local Compose had only PostgreSQL running. Both local delivery
schedules were already disabled (IDs 37 and 39). No schedule edits or
deployment occurred. Roll back by reverting the dashboard and local
guard changes and restarting local processes. Schedule enablement is separate.

- Django check passed. The matches suite passed 94 tests on isolated
  PostgreSQL, including permissions, saved and synthetic replay, queued
  delivery suppression and direct message/photo checks.
- Read-only local SQL counted 90 samples for fixture 1557519. A temporary
  local Django container verified delivery disabled and rendered HTTP 200
  with 90 rows assuming home favorite. 41 trailing, 42 other score states,
  seven ineligible periods and zero malformed samples.
- Ruff check and format, djLint and git diff whitespace checks passed.
  Next step is G2 review before implementing the planned experiments.

## December 23 weekly comparison

Feature continuation on `feature/football-analytics-architecture`, in progress.
The owner requested early research collection for an end-of-week comparison
of corner and yellow-card signals against legacy alerts in Django admin only.
Freeze pre-match inputs, show alerts and missing coverage with outcome
diagnostics, and isolate this experiment from delivery and live promotion.
Verify replay, permission checks, and the local cohort before handoff.

## December 23 local goal alert pilot

Feature continuation on `feature/football-analytics-architecture`, setup verified. Live outcomes pending.
The owner requested local goal triggers and a separate read-only admin
module for a first-day efficacy review. Capture all live competitions
locally because the existing monitored leagues have no December 23–24
fixtures. Use independent, versioned goal hypotheses with frozen evidence,
show graded and unresolved outcomes, and exclude Telegram. Verify the
schedule, replay boundaries, persistence, admin and database records.

### Local runtime and scope

The weekly comparison window was extended to start December 23. The
existing local corner and card monitors cover configured competitions
through Sunday. The weekly view includes additional captured fixtures and
skips favorite-dependent signals when frozen evidence is absent.

A date query returned 120 fixtures for December 23 and 63 for December 24
in Mexico City. Neither day had a fixture in the configured competitions.
The separate [goal monitor](../../../bet_app/apps/matches/goal_alerts.py)
therefore requests all live fixture IDs every minute and batches up to 20
details per request. This uses additional provider quota. Local settings
enable the task. The database schedule `Local goal pilot 2026-12-23`
stops new capture at December 28 00:00 Mexico City and expires at 06:02
after pending results can settle. A PostgreSQL advisory lock prevents
overlapping runs. Disable that schedule to pause. Keep local Docker,
Redis, PostgreSQL, Celery beat and worker running for collection.

[Migration 0015](../../../bet_app/apps/matches/migrations/0015_local_goal_alerts.py)
adds GoalSample and GoalAlert. Each normalized regulation observation
records its availability, teams, score, competition and counters. Exact
same-half deltas feed the two roadmap rules. GOAL_OVER_01 v1.0 uses
three shots on target because the source does not establish xG freshness.
GOAL_OVER_03 v1.1 uses bilateral shot volume. The first match per rule
and fixture fixes the sample, evidence and current total plus 0.5. A
1-0 score freezes over 1.5. A regulation 1-1 hits and 1-0 misses.
Score reversals, incompatible teams, abandoned games and unresolved
six-hour timeouts remain ungraded. Local alerts have no delivery path.
For rollback disable the task first, preserve the tables for review,
and revert the local application changes. No production rollout.

### Verification and handoff

The matches suite passed 99 tests on temporary PostgreSQL. An integration
test ran the collector with controlled provider responses, loaded both
read-only admin records as staff and compared fixture 701, sample FK and
line 1.5 by direct SQL. It verified deduplication, pending settlement,
a hit, a miss, a score reversal and missing red-card evidence. Local Django
applied 0015. Both list routes returned HTTP 200. The worker completed
the scheduled 00:21 Mexico City poll with zero live fixtures and no errors.
Django check, Ruff and template lint passed.

Review [architecture progress](../../main-architecture/architecture_update_progress.md)
on December 24. No real-world performance conclusion is available yet.

## December 23 Model B and paired benchmark

Feature continuation on `feature/football-analytics-architecture`, implementation and offline benchmark complete.
Implement Model B and compare against the existing linear Model A offline.
Freeze the research design before scoring. Include all archived live-sample
fixtures through December 22 UTC. Use the same pre-match fit, exact bound
observation and FT match total over current goals + 0.5 for each pair.
Estimate scoring share from earlier FT fixtures across competitions with
the same half and displayed minute, one observation per fixture. Require
20 fixtures and 20 goals. Use score gap (level, one, two or more) and any
red card as context when at least 20 similar fixtures exist. Estimate the
relative remaining goal rate with 30 pooled fixture equivalents for
shrinkage. Unknown context uses the pooled timing curve. Compare Brier,
log loss, reliability bins and paired fixture bootstrap intervals. Export
every slot and reason. Keep future holdout and live alerts independent.

### Implementation and verification

The [P2 comparison report](../../main-architecture/P2/p2_model_b_comparison.md)
records the model, example, data cut, command, evidence and limitations.
The read-only Django command reuses the pre-match fit, accepted replay
trace, slot selection and Model A settlement. The first run included 13
observations with later score reversals. The final run excludes these from
grading, retaining all records. Every A and B prediction reproduced across
runs. Verified 8,960 unique fixture/slot keys, identical paired observation,
line, market, period, scope and availability, with latest training evidence
before kickoff. The original Model A examples reproduced Brier 0.0744
and 0.0675. All 101 matches tests passed on isolated PostgreSQL. Ruff
check, formatting and diff checks passed.

The benchmark writes only a new local JSON Lines file. It requires no
migration, live credentials, scheduled work or alert policy change.
Model B reduced Brier by 0.00422 and log loss by 0.01101 on 4,546
pairs. Fixture-clustered intervals include zero. G2 owner review is
pending. Freeze future validation criteria before promoting any model.

## December 23 G2 approval and P3 shadow pilot

The owner approved G2 in chat on December 23, 2026. P2 is complete.
A remains the reference. B is the challenger. Freeze the next 400 distinct
monitored fixtures kicking off from 2026-12-23 12:45 UTC, ordered by kickoff
then provider fixture ID. Use the P2 archived LiveMatchSample contract and
retain misses and exclusions. Require lower paired Brier, natural log loss
and ten-bin calibration error for B before considering promotion. Report
coverage and paired fixture intervals. No automatic promotion. Reserve a
separate unseen holdout for P6. Rollback retains A and the archived evidence.

P3 feature continuation on `feature/football-analytics-architecture`.
Start with two existing local goal strategies. Require durable versioned
shadow decisions, deduplicated market opportunities, expiry and retirement,
read-only admin inspection, retry safety and zero notification ownership.
Verify locally before marking the implementation slice complete.

### P3 local implementation and verification

The first [P3 shadow slice](../../main-architecture/P3/goal_shadow.md)
is active. Local migration 0016 added GoalPolicyRevision, GoalDecision
and GoalOpportunity. The existing goal monitor shares its rule evaluations
with this policy. No new worker, polling cadence or notification owner.
The pilot uses a one-shot-on-target shortfall and 180-second lifetime.
The benchmark command now supports the frozen `--g2-validation` cohort.

Activated revision 1 at 12:44:45 UTC. Local Django admin lists returned
HTTP 200. At 12:46:24 UTC all 34 new samples had a decision. All skipped.
Read-only PostgreSQL verified the active revision and decision records.
Local staff views for revision 1 and decision 34 returned HTTP 200.
No qualifying live opportunity existed at that check. The PostgreSQL
integration test ran the collector path for fixture 701, inspected all
three staff detail pages, and compared revision, digest, sample, anchor,
action, state and relationships by direct SQL. The matches suite passed
108 tests including concurrent duplicate decisions, expiry, retirement,
score changes and grouping. The local synthetic burst and rollback steps
are recorded in the P3 document. G3 remains open for representative load,
outcome analysis and simulated delivery lifecycle validation.

### December 23 P3 evaluation and P4 offline parity

Continue on `feature/football-analytics-architecture`. Require read-only
reports for all shadow episodes, paired reactive timing and settlement,
and deterministic replay of saved corner and yellow-card forecast gates
with legacy deduplication. Surface missing evidence and disagreements.
Keep G3/G4 open and preserve notification ownership.

[Offline report instructions](../../main-architecture/P3/goal_shadow.md#offline-reports)
cover pairing and limitations. Local PostgreSQL returned three episodes,
one paired market and one expired candidate about 240 seconds before the
reactive capture. No candidate confirmed. Saved forecast replay matched
120 V1 corner, 231 V3 corner and 76 yellow alert keys with zero differences.
Ruff passed. Docker pytest passed all 12 tests in test_alert_parity,
test_goal_opportunities and test_goal_alerts after SQLite lacked the
PostgreSQL advisory lock. No routes, permissions, schema, settings or job
changes. Stop invoking the commands to roll back. Continue collecting
candidate outcomes and verify full as-of reconstruction and dispatch
isolation before closing the gates.

### December 23 continuous local capture and G3 reliability

On `feature/football-analytics-architecture`, remove December 28 capture
and task expiry from local goal monitoring only. Verify Beat persistence
and capture beyond cutoff. Exercise simulated claims, retry, crash,
expiry and retirement without outbound access. Benchmark concurrent
synthetic samples through durable commits on isolated PostgreSQL.

Local Beat entry `Local goal pilot 2026-12-23` now has empty kwargs and
no expiry. Verified enabled every minute and last_run_at advanced from
15:19 to 15:22 UTC. The existing task already defaults to continuous
capture. A mocked January 1 run verified post-cutoff collection. This
supersedes the original December 28 stop. For rollback before that date,
restore capture_until 2026-12-28T00:00:00-06:00 and expires 2026-12-28
12:02 UTC. Disable the entry to stop both capture and settlement.

[Benchmark and simulator](../../main-architecture/P3/goal_shadow.md#durable-benchmark-and-simulated-outbox)
passed 20 focused PostgreSQL tests after qualifying the queue state in
the simulated dispatch query. Ruff passed. No production schedule, schema,
permissions, API or delivery changes. G3 remains open for representative
volume and candidate outcome review.

### December 23 roadmap review preparation and P4 plan

Continue on `feature/football-analytics-architecture`. Preserve the audit
proposal with separate Codex and Claude assessments, a common baseline,
traceability and reconciliation process. Plan P4 around verified coverage,
missing evidence, reproducible tests and explicit G4 exit criteria.
Documentation only. No phase promotion.

The owner will run Claude later. Begin P4 execution now with a read-only
fixture ledger in check_alert_parity. Include every sampled fixture,
common forecast coverage, missing inputs and fixtures with no alert on
either path. Preserve the original alert-key results and test repeatability.

[Review brief](../../main-architecture/roadmap-review/README.md) and
[Claude instructions](../../main-architecture/roadmap-review/claude.md)
are ready. [P4 coverage](../../main-architecture/P4/README.md) adds a
coverage object to the existing JSON. Two SQLite parity tests passed with
migrations disabled. Ruff and file links passed. Two read-only PostgreSQL
reports on one snapshot were identical across 560 fixtures, including 59
with both inputs. All 427 alert keys matched. No configuration, schema,
route, permissions or live job changes. Freeze the cohort next. G4 open.

### December 23 P4 frozen cohort and eligibility

Continue on `feature/football-analytics-architecture`. Freeze source rows,
identities, version evidence and recorded alerts on a consistent snapshot.
Replay offline with a stable digest. Preserve absent data separately from
observable exclusions and evaluate reproducible forecast components without
using current results. Verify repeatability, no overwrite and edge cases.

[Snapshot, commands and evidence](../../main-architecture/P4/README.md#frozen-comparison--december-23)
cover 560 fixtures with 59 shared. Two offline runs agreed. Linux and
macOS retained the same 48 differences on fixture 1654478 after bounding
corner rounding by 1e-14 and requiring unchanged gates. Investigate historical
side assignments next. All 51 weekly roster entries were future kickoffs.
Seven focused tests in test_parity_replay and test_alert_parity passed on
PostgreSQL and SQLite. Ruff passed. No schema, route, schedule, permission
or delivery changes. Stop invoking replay_p4 to roll back. Preserve the
ignored archive for audit. G4 remains open.

### December 23 P4 team identity discrepancy

Continue on `feature/football-analytics-architecture`. Trace fixture 1654478
through archived provider IDs, prediction inputs and team counters. Preserve
history. Pin new prediction team IDs and prevent mismatched provider or
prediction sides from producing corner forecasts and alerts while retaining
raw evidence. Verify matching, reversed, missing and changed assignments,
plus reproducibility of the original frozen replay.

[Investigation and prospective guard](../../main-architecture/P4/README.md#identity-investigation--december-23)
document 81 consistent provider snapshots but 39 forecasts per side using
opponent history. The exact historical reassignment is unproven. Prediction
writers now pin IDs. Capture checks provider and locked match sides, logs
blocked versions and preserves evidence. Delivery skips changed sides.
No migration, routes, permissions, cadence or historical rewrites.

Deploy prediction and collector workers together before the next prediction
cycle. Existing unpinned predictions cannot generate new corner alerts.
Do not backfill team IDs from mutable match links. Roll back the worker
code together if necessary and retain JSON evidence. No production rollout
performed. Check a fresh prediction, capture and dispatch eligibility next.

PostgreSQL matches suite passed 129 tests, one opt-in benchmark skipped,
with TELEGRAM_GROUP_CHAT_ID, TELEGRAM_CORNERS_TOPIC_ID and
TELEGRAM_YELLOW_CARDS_TOPIC_ID unset for pytest. The initial run inherited
local destinations and failed eight routing tests. Ten focused SQLite
checks, Ruff and diff checks passed. Frozen replay retained the original
digest and 48 opposite-counter differences. G4 remains open.

### December 23 local simulator demo

On `feature/football-analytics-architecture`, add a standalone React frontend
and local simulation runner for synthetic, historical and edited historical
matches. Require deterministic strategy traces, playback, evidence and
reversible edits. Keep sample exports local and separate from the live
database. No production route, admin integration, delivery or scheduling.

[React simulator and runbook](../../../frontend/README.md) and
[local runner](../../../simulator/server.py) implement the three demo modes.
Loopback only, isolated SQLite rollback, no production routes, migrations,
schedules, real polling or delivery. Docker ignores the demo build inputs
and data file. Stop the standalone process for rollback. Synthetic data,
favorite assumptions, card fallback and unchanged quote inputs limit
interpretation. The demo does not close G3 or G4.

The read-only local export contained 560 fixtures. A full engine sweep
processed 30,695 captures with zero failures and empty sample and opportunity
tables afterward. Three simulator checks, Ruff and the frontend build passed.
Browser verification covered a 64′ goal invalidation and undo, historical
selection, modified score, ID lookup and blocked corners on fixture 1654478.

### December 23 authenticated local simulator API

Continue on `feature/football-analytics-architecture`. Move catalog and
simulation requests behind local Django Ninja with JWT, explicit frontend
CORS and CSRF checks. Require active staff, logout and expiration. Retain
the isolated engine, remove the unauthenticated standalone API, and verify
React integration and denial cases without production route changes.

[React setup and routes](../../../frontend/README.md#local-rest-api) and
[Ninja API](../../../simulator/api.py) use the existing Django Ninja,
python-jose and django-cors-headers packages. Local settings select
simulator.urls and permit credentialed CORS from the loopback React origin
on the simulator prefix. The local CSRF trusted-origin list also includes
that origin. Active Django staff can sign in by username. Dedicated one-hour
HttpOnly JWTs use a process-local key and revocable session cache. A server
restart clears sessions. Each run uses an isolated subprocess. The frontend
server no longer accepts API requests. No migration, job or production change.

Docker manage.py check and 19 simulator and user API tests passed. Verified
the browser sign-in form, allowed origin, anonymous 401 and old endpoint
404. Authenticated replay and logout used disposable test users. No personal
account login performed. Stop the frontend and revert local URL configuration
to disable this integration. Keep the old anonymous API disabled.
