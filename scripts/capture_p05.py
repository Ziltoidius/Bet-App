"""Capture one fixture's raw statistics in the isolated P0.5 directory."""

import argparse
import hashlib
import http.client
import json
import os
import shutil
import signal
import time
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from http import HTTPStatus
from pathlib import Path
from urllib.error import HTTPError
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler
from urllib.request import ProxyHandler
from urllib.request import Request
from urllib.request import build_opener

HOST = "https://v3.football.api-sports.io"
ENDPOINT = "/fixtures/statistics"
DESTINATION = Path("/Users/ziltoidian/Dev/Projects/Bet_P05")
MAX_REQUESTS = 30
MAX_SECONDS = 3600
MIN_INTERVAL = 60
MAX_BYTES = 100 * 1024 * 1024
MAX_RESPONSE_BYTES = 1024 * 1024


class CaptureDeadlineError(Exception):
    """The live pilot reached its runtime limit."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


def utc_now():
    return datetime.now(UTC).isoformat()


def append_record(manifest, **record):
    with manifest.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def remaining_quota(headers, name):
    try:
        return int(headers[name])
    except (KeyError, TypeError, ValueError):
        return 0


def capture_poll(opener, request, manifest, capture_id):
    try:
        try:
            response = opener.open(request, timeout=15)
        except HTTPError as error_response:
            response = error_response

        with response:
            received_at = utc_now()
            status = response.code
            daily = remaining_quota(response.headers, "x-ratelimit-requests-remaining")
            minute = remaining_quota(response.headers, "x-ratelimit-remaining")
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except (
        URLError,
        OSError,
        http.client.HTTPException,
        CaptureDeadlineError,
    ) as error:
        append_record(
            manifest,
            capture_id=capture_id,
            finished_at=utc_now(),
            error=type(error).__name__,
        )
        return None

    result = {
        "capture_id": capture_id,
        "received_at": received_at,
        "finished_at": utc_now(),
        "provider_timestamp": None,
        "http_status": status,
        "daily_remaining": daily,
        "minute_remaining": minute,
    }
    if len(body) > MAX_RESPONSE_BYTES:
        append_record(manifest, **result, error="response_too_large")
        return None

    filename = f"{capture_id:03}.body"
    temporary = manifest.parent / f"{filename}.partial"
    with temporary.open("xb") as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.rename(manifest.parent / filename)
    result.update(file=filename, sha256=hashlib.sha256(body).hexdigest())

    try:
        payload = json.loads(body)
        valid = (
            isinstance(payload, dict)
            and not payload.get("errors")
            and isinstance(payload.get("response"), list)
        )
    except (ValueError, UnicodeError):
        valid = False

    append_record(manifest, **result, valid_statistics_response=valid)
    if status != HTTPStatus.OK or not valid or minute < 1:
        return None
    return daily


def run(fixture_id, budget, reserve, api_key, destination):
    os.umask(0o077)
    if destination.is_symlink() or destination.stat().st_uid != os.getuid():
        msg = "Capture directory must be owned by the current user."
        raise SystemExit(msg)
    if destination.stat().st_mode & 0o077:
        msg = "Capture directory must have owner-only permissions."
        raise SystemExit(msg)
    if shutil.disk_usage(destination).free < MAX_BYTES:
        msg = "Capture directory needs at least 100 MiB free."
        raise SystemExit(msg)
    output = destination / "live-pilot"
    try:
        output.mkdir(mode=0o700)
    except FileExistsError:
        msg = "This pilot already has a capture directory."
        raise SystemExit(msg) from None

    manifest = output / "manifest.jsonl"
    append_record(
        manifest,
        provider="API-Football",
        endpoint=ENDPOINT,
        fixture_id=fixture_id,
        collector_version=1,
        expires_at=(datetime.now(UTC) + timedelta(days=7)).isoformat(),
        request_budget=budget,
        reserved_daily_requests=reserve,
    )
    params = urlencode({"fixture": fixture_id})
    request = Request(  # noqa: S310
        f"{HOST}{ENDPOINT}?{params}", headers={"x-apisports-key": api_key}
    )
    opener = build_opener(ProxyHandler({}), NoRedirect())
    deadline = time.monotonic() + MAX_SECONDS
    next_poll = time.monotonic()
    reason = "request_budget"
    for capture_id in range(1, budget + 1):
        if next_poll >= deadline:
            reason = "runtime_limit"
            break
        time.sleep(max(0, next_poll - time.monotonic()))
        if sum(path.stat().st_size for path in output.iterdir()) >= (
            MAX_BYTES - MAX_RESPONSE_BYTES - 65536
        ):
            reason = "storage_limit"
            break
        if time.monotonic() >= deadline:
            reason = "runtime_limit"
            break
        append_record(manifest, capture_id=capture_id, started_at=utc_now())
        next_poll = time.monotonic() + MIN_INTERVAL
        remaining = capture_poll(opener, request, manifest, capture_id)
        if remaining is None or remaining <= reserve:
            reason = "quota_or_poll_failure"
            break
    append_record(manifest, stopped_at=utc_now(), reason=reason)
    return output


def deadline_expired(_signum, _frame):
    raise CaptureDeadlineError


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-id", type=int, required=True)
    parser.add_argument("--requests", type=int, required=True)
    parser.add_argument("--reserve-daily", type=int, required=True)
    parser.add_argument("--daily-remaining", type=int, required=True)
    args = parser.parse_args()
    if args.fixture_id <= 0 or not 1 <= args.requests <= MAX_REQUESTS:
        parser.error("Use a positive fixture ID and a request budget of 1-30.")
    if args.reserve_daily < 0:
        parser.error("Daily reserve must be nonnegative.")
    if args.daily_remaining < args.reserve_daily + args.requests:
        parser.error(
            "Verified remaining quota must cover the reserve and pilot budget."
        )
    api_key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not api_key:
        parser.error("Set API_FOOTBALL_KEY in the collector environment.")
    signal.signal(signal.SIGALRM, deadline_expired)
    signal.alarm(MAX_SECONDS)
    try:
        print(  # noqa: T201
            run(
                args.fixture_id, args.requests, args.reserve_daily, api_key, DESTINATION
            )
        )
    except CaptureDeadlineError:
        msg = "Capture runtime limit reached."
        raise SystemExit(msg) from None
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    main()
