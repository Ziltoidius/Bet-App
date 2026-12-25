"""Emit normalized observations and gaps from a saved P0.5 full-match capture."""

import argparse
import hashlib
import json
import sys
from http import HTTPStatus
from pathlib import Path

from bet_app.apps.matches.legacy_observation_normalization import (
    normalize_legacy_export,
)
from bet_app.apps.matches.observation_normalization import normalize_fixture_detail


def saved_attempts(records):
    attempts = {}
    results = {}
    for row in records:
        if "capture_id" not in row:
            continue
        target = attempts if "started_at" in row else results
        key = row["capture_id"]
        if key in target:
            msg = f"Duplicate manifest record for capture {key}."
            raise ValueError(msg)
        target[key] = row
    if results.keys() - attempts.keys():
        msg = "Manifest has a result without an attempt."
        raise ValueError(msg)
    return [(attempt, results.get(key)) for key, attempt in sorted(attempts.items())]


def read_detail(folder, result, fixture_id):
    filename = result["file"]
    if Path(filename).name != filename:
        msg = "Manifest response file must be inside the capture folder."
        raise ValueError(msg)
    raw = (folder / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != result["sha256"]:
        msg = f"Checksum mismatch for {filename}."
        raise ValueError(msg)
    rows = json.loads(raw)["response"]
    if len(rows) != 1 or rows[0]["fixture"]["id"] != fixture_id:
        msg = f"Fixture mismatch for {filename}."
        raise ValueError(msg)
    return rows[0]


def normalize_capture(folder, run_id):
    manifest = folder / "manifest.jsonl"
    with manifest.open(encoding="utf-8") as stream:
        header = json.loads(next(stream))
        if header.get("endpoint") != "/fixtures" or "fixtures" not in header:
            msg = "Expected a P0.5 full-match capture manifest."
            raise ValueError(msg)
        pairs = saved_attempts(json.loads(line) for line in stream)

    for attempt, result in pairs:
        source = {"run_id": run_id, "capture_id": attempt["capture_id"]}
        if (
            result
            and result.get("http_status") == HTTPStatus.OK
            and result.get("valid_statistics_response")
        ):
            yield {
                "kind": "observation",
                **normalize_fixture_detail(
                    read_detail(folder, result, attempt["fixture_id"]),
                    source={**source, "sha256": result["sha256"]},
                    timing={**attempt, **result},
                ),
            }
        else:
            yield {
                "kind": "gap",
                "source": source,
                "fixture_id": attempt["fixture_id"],
                "request_started_at": attempt["started_at"],
                "reason": (result or {}).get("error")
                or ("UNUSABLE_RESPONSE" if result else "INCOMPLETE_ATTEMPT"),
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture_folder", type=Path)
    parser.add_argument(
        "--run-id", required=True, help="Stable identity of the original capture run."
    )
    parser.add_argument(
        "--legacy-export",
        action="store_true",
        help="Read a grouped sanitized legacy JSON export.",
    )
    args = parser.parse_args()
    if args.legacy_export:
        rows = normalize_legacy_export(
            json.loads(args.capture_folder.read_text()), args.run_id
        )
    else:
        rows = normalize_capture(args.capture_folder, args.run_id)
    for row in rows:
        sys.stdout.write(json.dumps(row, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
