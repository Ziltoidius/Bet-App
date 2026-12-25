"""Self-contained fixtures and reversible cumulative event changes."""

import gzip
import json
from datetime import UTC
from datetime import datetime
from datetime import timedelta
from pathlib import Path

from bet_app.apps.matches.observation_normalization import SIDES

ARCHIVE = Path(__file__).resolve().parents[1] / "db_dumps/simulation.jsonl.gz"
HALF = 45
SCENARIOS = {
    "pressure": "Late attacking pressure",
    "quiet": "Quiet match",
    "cards": "Card burst",
    "swap": "Reversed team identity",
    "expiry": "Candidate expiry",
}
EVENTS = {
    "goal": [],
    "shot": ["Total Shots"],
    "target": ["Total Shots", "Shots on Goal", "Shots insidebox"],
    "corner": ["Corner Kicks"],
    "yellow": ["Yellow Cards"],
    "red": ["Red Cards"],
    "foul": ["Fouls"],
}


def counters(minute, home, scenario):
    shots = (
        [4, 11, 17, 25, 33, 42, 49, 55, 57, 59, 62, 63, 64, 71, 83]
        if home
        else [9, 21, 31, 39, 47, 72, 85]
    )
    targets = [11, 25, 42, 57, 59, 64, 83] if home else [21, 39, 72]
    corners = [13, 28, 43, 60, 74] if home else [22, 54, 79]
    yellows = [59] if home else [64, 81]
    if scenario == "expiry" and home:
        targets.remove(64)
    if scenario == "cards":
        yellows = [56, 58] if home else [59]
    if scenario in {"quiet", "cards"}:
        shots, targets, corners = [21, 51], [], []
    if scenario == "quiet":
        yellows = []

    def count(times):
        return sum(t <= minute for t in times)

    return {
        "Total Shots": count(shots),
        "Shots on Goal": count(targets),
        "Shots insidebox": count(targets),
        "Corner Kicks": count(corners),
        "Yellow Cards": count(yellows),
        "Red Cards": 0,
        "Fouls": minute // (7 if home else 9),
    }


def synthetic(key):
    start = datetime(2026, 12, 1, 18, tzinfo=UTC)
    rows = []
    for minute in range(91):
        captured = start + timedelta(minutes=minute + (15 if minute > HALF else 0))
        scores = [
            sum(t <= minute for t in (25, 83)),
            sum(t <= minute for t in (21, 39)),
        ]
        if key in {"quiet", "cards"}:
            scores = [0, 0]
        rows.append(
            {
                "fixture": 701,
                "id": minute + 1,
                "minute": minute,
                "period": "1H" if minute <= HALF else "2H",
                "captured": captured.isoformat(),
                "kickoff": start.isoformat(),
                "score": dict(zip(SIDES, scores, strict=True)),
                "teams": [1, 2],
                "provider": [2, 1] if key == "swap" else [1, 2],
                "statistics": [
                    {
                        "team": {"id": team},
                        "statistics": [
                            {"type": label, "value": value}
                            for label, value in counters(minute, team == 1, key).items()
                        ],
                    }
                    for team in (1, 2)
                ],
                "forecasts": {
                    side: {
                        "baseline": 6,
                        "recent_results": [{"corners": 3}, {"corners": 6}],
                    }
                    for side in SIDES
                },
                "market": {
                    "status": "available",
                    "checked": captured.isoformat(),
                    "updated": captured.isoformat(),
                    "minute": minute,
                    "quotes": [
                        {
                            "scope": "home",
                            "line": "4.5",
                            "decimal_odds": 1.9,
                            "suspended": False,
                        }
                    ],
                },
            }
        )
    return {
        "id": key,
        "name": SCENARIOS[key],
        "teams": ["Northbridge FC", "Eastport United"],
        "rows": rows,
    }


def catalog():
    result = {}
    if ARCHIVE.exists():
        with gzip.open(ARCHIVE, "rb") as stream:
            for line in stream:
                match = json.loads(line)
                result[match["id"]] = (match["name"], line)
    return result


def apply_events(rows, edits):
    for edit in edits:
        index = edit["index"]
        side = edit["side"]
        kind = edit["kind"]
        if (
            type(index) is not int
            or not 0 <= index < len(rows)
            or side not in SIDES
            or kind not in EVENTS
        ):
            raise ValueError
        for row in rows[index:]:
            if kind == "goal":
                if row["score"].get(side) is not None:
                    row["score"][side] += 1
                continue
            team = row["teams"][SIDES.index(side)]
            for block in row["statistics"]:
                if block["team"]["id"] == team:
                    for stat in block["statistics"]:
                        if stat["type"] in EVENTS[kind] and type(stat["value"]) is int:
                            stat["value"] += 1
