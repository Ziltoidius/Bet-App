"""Compare two live fixtures' bundled statistics with standalone statistics."""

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
from urllib.parse import urlencode
from urllib.request import ProxyHandler
from urllib.request import Request
from urllib.request import build_opener

from scripts.capture_p05 import DESTINATION
from scripts.capture_p05 import HOST
from scripts.capture_p05 import CaptureDeadlineError
from scripts.capture_p05 import NoRedirect
from scripts.capture_p05 import append_record
from scripts.capture_p05 import capture_poll
from scripts.capture_p05 import deadline_expired
from scripts.capture_p05 import remaining_quota
from scripts.capture_p05 import utc_now

ROUNDS = 5
INTERVAL_SECONDS = 60
REQUESTS_PER_ROUND = 3
FIXTURE_COUNT = 2
REQUEST_CAP = 1 + ROUNDS * REQUESTS_PER_ROUND
RUNTIME_SECONDS = 420
RESERVE = 60_000
LIVE_STATUS = {"1H", "2H"}
COUNTERS = ("Corner Kicks", "Yellow Cards")


def read_response(output, capture_id):
    return json.loads((output / f"{capture_id:03}.body").read_bytes())["response"]


def counters(teams):
    return {
        str(team["team"]["id"]): {
            stat["type"]: stat["value"]
            for stat in team["statistics"]
            if stat["type"] in COUNTERS
        }
        for team in teams
    }


def request(api_key, endpoint, **params):
    return Request(  # noqa: S310
        f"{HOST}/{endpoint}?{urlencode(params)}",
        headers={"x-apisports-key": api_key},
    )


def preflight(opener, api_key, manifest):
    append_record(manifest, kind="quota_check_started", at=utc_now())
    with opener.open(request(api_key, "status"), timeout=10) as response:
        # Status includes account information. Persist only quota counts.
        quota = json.loads(response.read(65_537))["response"]["requests"]
        daily = int(quota["limit_day"]) - int(quota["current"])
        minute = remaining_quota(response.headers, "x-ratelimit-remaining")
    append_record(manifest, kind="quota_check_finished", daily=daily, minute=minute)
    return daily >= RESERVE + REQUEST_CAP - 1 and minute >= REQUESTS_PER_ROUND


def poll(opener, manifest, capture_id, fixture_ids, api_key):
    batch = len(fixture_ids) == FIXTURE_COUNT
    endpoint = "fixtures" if batch else "fixtures/statistics"
    params = (
        {"ids": "-".join(map(str, fixture_ids))}
        if batch
        else {"fixture": fixture_ids[0]}
    )
    append_record(
        manifest,
        capture_id=capture_id,
        started_at=utc_now(),
        endpoint=endpoint,
        fixture_ids=fixture_ids,
    )
    daily_remaining = capture_poll(
        opener,
        request(api_key, endpoint, **params),
        manifest,
        capture_id,
    )
    if daily_remaining is None or daily_remaining <= RESERVE:
        return None
    return read_response(manifest.parent, capture_id)


def run_round(opener, manifest, fixture_ids, api_key, round_number):
    first_capture = (round_number - 1) * REQUESTS_PER_ROUND + 1
    batch = poll(opener, manifest, first_capture, fixture_ids, api_key)
    if batch is None:
        return "quota_or_poll_failure"
    fixtures = {data["fixture"]["id"]: data for data in batch}
    if len(batch) != len(fixture_ids) or set(fixtures) != set(fixture_ids):
        return "batch_fixture_mismatch"
    statuses = {key: data["fixture"]["status"] for key, data in fixtures.items()}
    if round_number == 1 and any(
        status["short"] not in LIVE_STATUS for status in statuses.values()
    ):
        return "fixtures_not_both_in_play"

    for index, key in enumerate(fixture_ids, 1):
        capture_id = first_capture + index
        direct = poll(opener, manifest, capture_id, [key], api_key)
        if direct is None:
            return "quota_or_poll_failure"
        entry = fixtures[key]
        append_record(
            manifest,
            kind="comparison",
            round=round_number,
            fixture_id=key,
            batch_capture_id=first_capture,
            standalone_capture_id=capture_id,
            clock=statuses[key],
            score=entry.get("goals"),
            event_count=len(entry.get("events") or []),
            events_present="events" in entry,
            batch_counters=counters(entry.get("statistics") or []),
            standalone_counters=counters(direct),
        )
    return None


def run(fixture_ids, api_key, output):
    manifest = output / "manifest.jsonl"
    append_record(
        manifest,
        fixture_ids=fixture_ids,
        request_cap=REQUEST_CAP,
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
    )
    opener = build_opener(ProxyHandler({}), NoRedirect())
    if not preflight(opener, api_key, manifest):
        return "insufficient_quota"
    for number in range(1, ROUNDS + 1):
        reason = run_round(opener, manifest, fixture_ids, api_key, number)
        if reason:
            return reason
        if number < ROUNDS:
            time.sleep(INTERVAL_SECONDS)
    return "completed"


def launch(parser, fixture_ids, output):
    api_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not api_key:
        parser.error("Set API_FOOTBALL_KEY in the collector environment.")
    storage = DESTINATION.stat()
    if (
        DESTINATION.is_symlink()
        or storage.st_uid != os.getuid()
        or storage.st_mode & 0o077
        or shutil.disk_usage(DESTINATION).free < 100 * 1024 * 1024
    ):
        parser.error("The capture directory needs owner-only access and 100 MiB free.")
    os.umask(0o077)
    try:
        output.mkdir(mode=0o700)
    except FileExistsError:
        parser.error("A batch diagnostic directory already exists for this day.")

    signal.signal(signal.SIGALRM, deadline_expired)
    signal.alarm(RUNTIME_SECONDS)
    try:
        reason = run(fixture_ids, api_key, output)
    except CaptureDeadlineError:
        reason = "runtime_limit"
    except KeyboardInterrupt:
        reason = "manual_stop"
    except (OSError, KeyError, TypeError, ValueError) as error:
        reason = type(error).__name__
    finally:
        signal.alarm(0)
    append_record(output / "manifest.jsonl", stopped_at=utc_now(), reason=reason)
    sys.stdout.write(f"{reason}: {output}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture_ids", nargs=FIXTURE_COUNT, type=int)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if len(set(args.fixture_ids)) != FIXTURE_COUNT or min(args.fixture_ids) <= 0:
        parser.error("Supply two distinct positive fixture IDs.")
    output = DESTINATION / f"batch-diagnostic-{datetime.now(UTC).date()}"
    if args.live:
        launch(parser, args.fixture_ids, output)
    else:
        sys.stdout.write(
            f"Fixtures {args.fixture_ids}; {ROUNDS} rounds; "
            f"{REQUEST_CAP} requests maximum. Output: {output}\n"
        )


if __name__ == "__main__":
    main()
