# Touchline local match simulator

Use the project's Python 3.13 virtual environment and Node 24 from the
repository root. Start the local Django service and its dependencies.
Install frontend packages once, then start the static React server.

```sh
docker compose -f docker-compose.local.yml up -d django
npm ci --prefix frontend
npm run dev --prefix frontend
```

Open http://127.0.0.1:5173/ using that exact host. Sign in with the
username and password of an active local Django staff account. No accounts
are created automatically. Restart the frontend after source changes.
Ctrl+C stops it. Django serves the simulator API on port 8000 only with
config.settings.local. The frontend server exposes just the built assets.

## Local REST API

All paths below are relative to http://127.0.0.1:8000/api/simulator/.
The credentialed CORS allowlist covers http://127.0.0.1:5173 only for
this API path. Use the same host on both ports. Send credentials on each
request and the X-CSRFToken header from session on all POST requests.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | session | Get the masked CSRF token, username and expiration or a signed-out state |
| POST | login | Submit username and password, receive an HttpOnly JWT cookie |
| GET | catalog | List scenarios and local archive fixtures |
| POST | run | Return a fresh trace for a scenario or fixture with up to 100 edits |
| POST | logout | Revoke this session and expire its cookie |

Example run body for a goal added at the 65th observation.

```json
{"id":"pressure","favorite":"home","edits":[{"index":64,"side":"home","kind":"goal"}]}
```

The [simulator JWT](../simulator/auth.py) has a one-hour lifetime and a
dedicated audience and cookie path. The signing key and session cache are
process-local. A Django restart requires another sign-in. Use a single
local server process. The browser never needs to read the JWT. Only local
HTTP is supported. No production routes or production authentication changes.

## Try it

* Synthetic opens at 64′. Step back twice and advance to follow the candidate,
  armed and confirmed states. Apply a home goal at 64′ to invalidate the
  pending opportunity. Undo restores the original decision. The other presets
  exercise a quiet match, a card burst, team reversal and expiry at 65′.
* Historical uses the optional local archive. Search by name or fixture ID.
  The favorite starts unknown. Selecting a side is a hypothetical assumption.
  Fixture 1654478 is explicitly excluded from corner evaluation because of the
  [documented mapping discrepancy](../docs/main-architecture/P4/README.md).
* Modified replay copies a historical fixture. Add events to one side at the
  selected capture. Changes accumulate from there forward. Only reported
  counters can change. A goal changes the score alone. A shot on target adds
  one shot, one on target and one inside the box. No later reactions or new
  prices are generated. Use Undo or Clear all. Changing fixture or mode resets
  edits. Export trace saves the selected run and edit list as local JSON.

Playback advances one observation per second at 1×. Strategy windows use
match minutes. Candidate lifetime uses capture timestamps regardless of speed.
Expand a strategy for its evidence. The event log shows observed changes
and goal opportunity transitions. A rule match does not guarantee delivery.

## Local historical data

With local Compose running, refresh the ignored db_dumps/simulation.jsonl.gz
from saved observations. This replaces only the simulator export. Reload
the page to pick up changes. Synthetic mode works without the export.

```sh
docker compose -f docker-compose.local.yml exec -T django /entrypoint python manage.py shell -c 'from simulator.export import export; print(export())'
```

The [engine](../simulator/engine.py) evaluates existing goal rules and opportunity
transitions, S01, V1 corner forecasts, V3 corner quotes and the V3 card regime.
Each request starts a [worker](../simulator/worker.py) with private
in-memory SQLite and rolls the run back before exiting. Cards use the global 3.8 fallback. Historical corner estimates reuse
saved baseline and recent results. Synthetic estimates assume six expected
corners per team and illustrative prices. Historical quotes retain the
recorded availability decision. There is no delivery, settlement, or worker
timing simulation. These outputs are for scenario testing, not G4 approval.

Run `.venv/bin/python -m simulator.checks` independently to check repeatability,
rollback, scenario transitions and archive isolation. Use `npm run build --prefix frontend`
to rebuild the browser assets.

Test the API with `docker compose -f docker-compose.local.yml exec -T django /entrypoint pytest -q simulator/test_api.py`.
