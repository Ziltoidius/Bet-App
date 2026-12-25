"""Replay normalized observations and derive same-half counter deltas."""

from datetime import datetime
from decimal import Decimal

from .observation_normalization import METRICS
from .observation_normalization import SIDES
from .observation_normalization import nonnegative_int

WINDOW_MINUTES = (5, 10, 15, 30)
HALF_MINUTE_BOUNDS = {"FIRST_HALF": (0, 45), "SECOND_HALF": (45, 90)}
HALVES = set(HALF_MINUTE_BOUNDS)
PERIOD_ORDER = {
    "SCHEDULED": 0,
    "FIRST_HALF": 1,
    "HALFTIME": 2,
    "SECOND_HALF": 3,
    "OUT_OF_REGULATION": 4,
    "FULL_TIME": 5,
}


def availability(row):
    key = "available_at_utc" if row["kind"] == "observation" else "request_started_at"
    value = datetime.fromisoformat(row[key])
    if value.utcoffset() is None:
        msg = "Replay timestamps must include a UTC offset."
        raise ValueError(msg)
    return value


def source_key(row):
    return row["source"]["run_id"], row["source"]["capture_id"]


def match_clock_order(row):
    clock = row["raw_clock"]
    return (
        PERIOD_ORDER[row["period"]],
        nonnegative_int(clock["elapsed"]) or 0,
        nonnegative_int(clock["extra"]) or 0,
    )


def metric_value(row, side, metric):
    value = row["teams"][side].get(metric)
    return Decimal(value) if metric == "xg" and value is not None else value


def metric_delta(observations, side, metric):
    first = metric_value(observations[0], side, metric)
    last = metric_value(observations[-1], side, metric)
    if first is None or last is None:
        return {"status": "MISSING_ENDPOINT", "delta": None}

    previous = first
    for row in observations[1:]:
        value = metric_value(row, side, metric)
        if value is None:
            continue
        if value < previous:
            return {
                "status": "COUNTER_DECREASE",
                "delta": None,
                "correction_observation_id": row["observation_id"],
            }
        previous = value

    delta = last - first
    return {"status": "AVAILABLE", "delta": str(delta) if metric == "xg" else delta}


def outside_half_bounds(row):
    bounds = HALF_MINUTE_BOUNDS.get(row["period"])
    elapsed = nonnegative_int(row["raw_clock"]["elapsed"])
    return (
        bounds is not None
        and elapsed is not None
        and not bounds[0] <= elapsed <= bounds[1]
    )


def regulation_minute(row):
    if (
        row["period"] not in HALVES
        or row["clock_precision"] != "minute"
        or outside_half_bounds(row)
    ):
        return None
    clock = row["raw_clock"]
    if clock["extra"] is not None and nonnegative_int(clock["extra"]) != 0:
        return None
    return nonnegative_int(clock["elapsed"])


def rolling_windows(history, current):
    """Return window evidence using only accepted observations before current."""
    minute = regulation_minute(current)
    same_half = [row for row in history if row["period"] == current["period"]]
    anchors = {
        anchor_minute: index
        for index, row in enumerate(same_half)
        if (anchor_minute := regulation_minute(row)) is not None
    }

    windows = []
    for duration in WINDOW_MINUTES:
        window = {
            "target_minutes": duration,
            "current_observation_id": current["observation_id"],
        }
        if minute is None:
            windows.append({**window, "status": "INELIGIBLE_CLOCK"})
            continue
        index = anchors.get(minute - duration)
        if index is None:
            windows.append({**window, "status": "MISSING_SAME_HALF_ANCHOR"})
            continue

        observations = [*same_half[index:], current]
        anchor = observations[0]
        windows.append(
            {
                **window,
                "status": "ANCHORED",
                "anchor_observation_id": anchor["observation_id"],
                "match_elapsed_delta_minutes": duration,
                "match_elapsed_precision": "minute",
                "teams": {
                    side: {
                        metric: metric_delta(observations, side, metric)
                        for metric in METRICS.values()
                    }
                    for side in SIDES
                },
            }
        )
    return windows


def replay_observations(rows):
    """Yield an as-of trace ordered by recorded availability and capture ID."""
    seen = {}
    histories = {}
    for row in sorted(rows, key=lambda item: (availability(item), source_key(item))):
        identity = source_key(row)
        if identity in seen:
            if seen[identity] != row:
                msg = f"Conflicting replay records for capture {identity}."
                raise ValueError(msg)
            continue
        seen[identity] = row

        if row["kind"] == "gap":
            yield {"status": "CAPTURE_GAP", "observation": row, "windows": []}
            continue

        if row["period"] not in PERIOD_ORDER:
            yield {"status": "UNKNOWN_PERIOD", "observation": row, "windows": []}
            continue

        key = row["fixture_key"]
        history = histories.setdefault((key["provider"], key["fixture_id"]), [])
        if outside_half_bounds(row):
            yield {
                "status": "INELIGIBLE_MATCH_CLOCK",
                "observation": row,
                "windows": rolling_windows(history, row),
            }
            continue
        if history and match_clock_order(row) < match_clock_order(history[-1]):
            yield {"status": "LATE_MATCH_CLOCK", "observation": row, "windows": []}
            continue

        windows = rolling_windows(history, row)
        history.append(row)
        yield {"status": "ACCEPTED", "observation": row, "windows": windows}
