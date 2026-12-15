"""Plan or capture up to three complete fixtures without Django or Telegram."""

import argparse
import json
import os
import shutil
import signal
import sys
import time
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from urllib.request import ProxyHandler
from urllib.request import Request
from urllib.request import build_opener
from zoneinfo import ZoneInfo

from scripts.capture_p05 import DESTINATION
from scripts.capture_p05 import HOST
from scripts.capture_p05 import MAX_BYTES
from scripts.capture_p05 import MAX_RESPONSE_BYTES
from scripts.capture_p05 import MIN_INTERVAL
from scripts.capture_p05 import CaptureDeadlineError
from scripts.capture_p05 import NoRedirect
from scripts.capture_p05 import append_record
from scripts.capture_p05 import capture_poll
from scripts.capture_p05 import deadline_expired
from scripts.capture_p05 import utc_now

MEXICO = ZoneInfo("America/Mexico_City")
WINDOW = timedelta(minutes=135)
PRE_KICKOFF = timedelta(minutes=3)
ROUNDS_PER_FIXTURE = 135
MAX_FIXTURES = 3
TERMINAL = {"FT", "AET", "PEN", "CAN", "ABD", "PST", "AWD", "WO"}


def fixture_spec(value):
    try:
        fixture, kickoff = value.split("@", 1)
        identifier = int(fixture)
        kickoff = datetime.fromisoformat(kickoff)
        if identifier > 0 and kickoff.utcoffset() is not None:
            return identifier, kickoff.astimezone(UTC)
    except ValueError:
        pass
    msg = "Use a positive fixture ID and timezone-aware kickoff as ID@ISO_DATETIME."
    raise argparse.ArgumentTypeError(msg)


def complete_capture(body, fixture_id):
    rows = json.loads(body.read_bytes())["response"]
    if len(rows) != 1 or rows[0]["fixture"]["id"] != fixture_id:
        msg = "API-Football did not return the requested fixture."
        raise ValueError(msg)
    fixture = rows[0]
    status = fixture["fixture"]["status"]["short"]
    if status != "FT":
        return status in TERMINAL
    team_ids = {fixture["teams"][side]["id"] for side in ("home", "away")}
    complete_teams = {
        team["team"]["id"]
        for team in fixture.get("statistics", [])
        if {
            stat["type"]
            for stat in team["statistics"]
            if type(stat.get("value")) is int
        }
        >= {"Corner Kicks", "Yellow Cards"}
    }
    return team_ids <= complete_teams


def capture_fixture(opener, api_key, manifest, capture_id, fixture_id):
    request = Request(  # noqa: S310
        f"{HOST}/fixtures?id={fixture_id}", headers={"x-apisports-key": api_key}
    )
    append_record(
        manifest,
        capture_id=capture_id,
        fixture_id=fixture_id,
        started_at=utc_now(),
    )
    remaining = capture_poll(opener, request, manifest, capture_id)
    if remaining is None:
        return None, False
    body = manifest.parent / f"{capture_id:03}.body"
    try:
        finished = complete_capture(body, fixture_id)
    except (KeyError, TypeError, ValueError):
        append_record(
            manifest, invalid_capture_id=capture_id, error="unexpected_fixture"
        )
        return None, False
    return remaining, finished


def collect(args, api_key, output):
    manifest = output / "manifest.jsonl"
    append_record(
        manifest,
        endpoint="/fixtures",
        collector_version=2,
        fixtures=[
            {"id": key, "kickoff": value.isoformat()} for key, value in args.fixture
        ],
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
        request_budget=args.requests,
        reserved_daily_requests=args.reserve_daily,
    )
    opener = build_opener(ProxyHandler({}), NoRedirect())
    finished = set()
    attempts = 0
    next_poll = {key: kickoff - PRE_KICKOFF for key, kickoff in args.fixture}
    deadlines = {key: start + WINDOW for key, start in next_poll.items()}
    while attempts < args.requests:
        now = datetime.now(UTC)
        pending = {
            key: due
            for key, due in next_poll.items()
            if key not in finished and max(now, due) < deadlines[key]
        }
        if not pending:
            break
        key = min(pending, key=pending.__getitem__)
        wait = (pending[key] - now).total_seconds()
        if wait > 0:
            time.sleep(wait)
            continue
        if sum(path.stat().st_size for path in output.iterdir()) >= (
            MAX_BYTES - MAX_RESPONSE_BYTES - 65536
        ):
            return "storage_limit"
        attempts += 1
        remaining, complete = capture_fixture(opener, api_key, manifest, attempts, key)
        next_poll[key] = datetime.now(UTC) + timedelta(seconds=MIN_INTERVAL)
        if remaining is None or remaining <= args.reserve_daily:
            return "quota_or_poll_failure"
        if complete:
            finished.add(key)
            append_record(manifest, fixture_stopped=key, at=utc_now())
    if len(finished) == len(args.fixture):
        return "fixtures_terminal"
    return "request_budget" if attempts == args.requests else "fixture_window_ended"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=fixture_spec, action="append", required=True)
    parser.add_argument("--requests", type=int, help="Approved total request cap.")
    parser.add_argument("--daily-remaining", type=int)
    parser.add_argument("--reserve-daily", type=int)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    ids = {key for key, _ in args.fixture}
    dates = {kickoff.astimezone(MEXICO).date() for _, kickoff in args.fixture}
    if len(args.fixture) != len(ids) or len(ids) > MAX_FIXTURES or len(dates) != 1:
        parser.error("Supply one to three distinct fixtures on one Mexico City date.")
    plan_cap = ROUNDS_PER_FIXTURE * len(ids)
    date = dates.pop()
    output = DESTINATION / f"full-match-{date}"
    if not args.live:
        sys.stdout.write(
            f"{len(ids)} fixtures, at most {plan_cap} requests. Output: {output}\n"
        )
        return
    launch(parser, args, date, plan_cap, output)


def launch(parser, args, date, plan_cap, output):
    if args.requests is None or not 1 <= args.requests <= plan_cap:
        parser.error(f"Set an approved request cap between 1 and {plan_cap}.")
    if (
        args.daily_remaining is None
        or args.reserve_daily is None
        or args.reserve_daily < 0
        or args.daily_remaining < args.reserve_daily + args.requests
    ):
        parser.error(
            "Verified remaining quota must cover the pilot budget and daily reserve."
        )
    api_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not api_key:
        parser.error("Set API_FOOTBALL_KEY in the standalone environment.")

    now = datetime.now(UTC)
    first = min(kickoff for _, kickoff in args.fixture) - PRE_KICKOFF
    last = max(kickoff for _, kickoff in args.fixture) - PRE_KICKOFF + WINDOW
    if now > first or date != now.astimezone(MEXICO).date():
        parser.error("Start on matchday before the first fixture's pre-kickoff window.")
    storage = DESTINATION.stat()
    if (
        DESTINATION.is_symlink()
        or storage.st_uid != os.getuid()
        or storage.st_mode & 0o077
        or shutil.disk_usage(DESTINATION).free < MAX_BYTES
    ):
        parser.error("Destination must be owner-only with at least 100 MiB free.")
    os.umask(0o077)
    try:
        output.mkdir(mode=0o700)
    except FileExistsError:
        parser.error("The full-match directory already exists for this date.")
    signal.signal(signal.SIGALRM, deadline_expired)
    signal.alarm(max(1, int((last - now).total_seconds())))
    try:
        reason = collect(args, api_key, output)
    except CaptureDeadlineError:
        reason = "runtime_limit"
    except KeyboardInterrupt:
        reason = "manual_stop"
    finally:
        signal.alarm(0)
    append_record(output / "manifest.jsonl", stopped_at=utc_now(), reason=reason)
    sys.stdout.write(f"{reason}: {output}\n")


if __name__ == "__main__":
    main()
