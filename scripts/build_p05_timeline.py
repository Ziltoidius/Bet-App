"""Build an offline statistics timeline with optional saved match context."""

import argparse
import hashlib
import json
import sys
from bisect import bisect_right
from datetime import datetime
from http import HTTPStatus
from pathlib import Path

METRICS = (
    "Corner Kicks",
    "Yellow Cards",
    "Red Cards",
    "Shots on Goal",
    "Shots insidebox",
    "Total Shots",
    "expected_goals",
)
MAX_CONTEXT_AGE_SECONDS = 120


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        msg = "An observation timestamp is missing its UTC offset."
        raise ValueError(msg)
    return parsed


def saved_context(fixtures, fixture_id):
    matches = [row for row in fixtures if str(row["fixture_id"]) == str(fixture_id)]
    if len(matches) > 1:
        msg = "Context contains duplicate records for the pilot fixture."
        raise ValueError(msg)
    if not matches:
        return [], None
    match = matches[0]
    samples = sorted(
        match["samples"],
        key=lambda row: (timestamp(row["captured_at"]), row["sample_id"]),
    )
    settlement = (
        {"score": match["final_score"], "counts": match.get("final_counts")}
        if match.get("status") == "FT"
        else None
    )
    return samples, settlement


def context_at(samples, times, observed_at):
    index = bisect_right(times, observed_at) - 1
    if index < 0:
        return {"status": "no_prior_observation"}
    sample = samples[index]
    age = (observed_at - times[index]).total_seconds()
    if age > MAX_CONTEXT_AGE_SECONDS:
        return {"status": "prior_observation_too_old", "age_seconds": age}
    return {
        "status": "matched",
        "age_seconds": age,
        "sample_id": sample["sample_id"],
        "captured_at": sample["captured_at"],
        "phase": sample.get("phase"),
        "elapsed_minute": sample.get("elapsed_minute"),
        "score": sample.get("score"),
    }


def statistics_for(pilot, result, fixture_id):
    filename = result["file"]
    if Path(filename).name != filename:
        msg = "Manifest body filename must be relative to the pilot folder."
        raise ValueError(msg)
    raw = (pilot / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != result["sha256"]:
        msg = f"Checksum mismatch for {filename}."
        raise ValueError(msg)
    payload = json.loads(raw)
    if str(payload["parameters"]["fixture"]) != str(fixture_id):
        msg = f"Fixture mismatch for {filename}."
        raise ValueError(msg)
    teams = {}
    for team in payload["response"]:
        counts = {stat["type"]: stat["value"] for stat in team["statistics"]}
        teams[str(team["team"]["id"])] = {name: counts.get(name) for name in METRICS}
    return teams


def build_timeline(pilot, fixtures):
    manifest = pilot / "manifest.jsonl"
    records = [json.loads(line) for line in manifest.read_text().splitlines()]
    header = records[0]
    fixture_id = header["fixture_id"]
    samples, settlement = saved_context(fixtures, fixture_id)
    times = [timestamp(sample["captured_at"]) for sample in samples]

    attempts = {}
    results = {}
    for row in records[1:]:
        capture_id = row.get("capture_id")
        if capture_id is None:
            continue
        target = attempts if "started_at" in row else results
        if capture_id in target:
            msg = f"Duplicate manifest record for capture {capture_id}."
            raise ValueError(msg)
        target[capture_id] = row
    if results.keys() - attempts.keys():
        msg = "Manifest has results without corresponding attempts."
        raise ValueError(msg)

    polls = []
    for capture_id, attempt in sorted(attempts.items()):
        result = results.get(capture_id, {})
        poll = {
            "capture_id": capture_id,
            "request_started_at": attempt["started_at"],
            "headers_received_at": result.get("received_at"),
            "request_finished_at": result.get("finished_at"),
            "status": "incomplete",
            "teams": {},
            "context": {"status": "no_statistics_observation"},
        }
        if result:
            poll["http_status"] = result.get("http_status")
            poll["status"] = "failed"
            poll["error"] = result.get("error")
        if (
            result.get("valid_statistics_response")
            and result.get("http_status") == HTTPStatus.OK
        ):
            poll["teams"] = statistics_for(pilot, result, fixture_id)
            observed_at = timestamp(result["finished_at"])
            poll["status"] = "captured"
            poll["context"] = context_at(samples, times, observed_at)
        polls.append(poll)

    return {
        "fixture_id": fixture_id,
        "expires_at": header["expires_at"],
        "context_source": "legacy_saved_observations",
        "maximum_context_age_seconds": MAX_CONTEXT_AGE_SECONDS,
        "settlement": settlement,
        "polls": polls,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("--context", help="Saved fixture JSON path, or - for stdin.")
    args = parser.parse_args()
    if args.context == "-":
        fixtures = json.load(sys.stdin)
    elif args.context:
        fixtures = json.loads(Path(args.context).read_text())
    else:
        fixtures = []
    json.dump(build_timeline(args.pilot, fixtures), sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
