"""Replay stored counters without accessing current team history or results."""

import gzip
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from itertools import groupby
from operator import itemgetter
from types import SimpleNamespace

from . import corner_forecast as corners
from . import corner_markets as markets
from . import yellow_card_regimes as regimes
from . import yellow_cards as cards
from .parity_archive import VERSION
from .parity_archive import digest
from .parity_archive import rule_sources

SIDES = ("home", "away")
PROBABILITY_TOLERANCE = 1e-14


def window_status(row, periods, start, end):
    if (
        row["period"] in {"HT", "FT", "AET", "PEN", "ET", "BT", "1H", "2H"}
        and row["period"] not in periods
    ):
        return "INELIGIBLE_PERIOD"
    if row["period"] not in periods or row["minute"] is None:
        return "MISSING_CLOCK"
    if not start <= row["minute"] <= end:
        return "INELIGIBLE_MINUTE"
    return None


def same_forecast(saved, expected, gate):
    if saved == expected:
        return True
    # libm exp can differ in the last bits across hosts. Never relax gate decisions.
    if "probability" not in saved or "probability" not in expected:
        return False
    return (
        abs(saved["probability"] - expected["probability"]) <= PROBABILITY_TOLERANCE
        and saved | {"probability": expected["probability"]} == expected
        and gate(saved) == gate(expected)
    )


def corner_check(row, prior, prediction, side, team):
    status = window_status(
        row, ("1H", "2H"), corners.MIN_FORECAST_MINUTE, corners.REGULATION_MINUTES - 1
    )
    identity = row.get("corner_identity", {})
    status = status or identity.get("blocked", {}).get("prediction")
    if status:
        return status
    if not row["kickoff"] or not prediction:
        return "MISSING_PREDICTION"
    if prediction["captured_at"] >= min(row["kickoff"], row["captured"]):
        return "NO_AS_OF_PREDICTION"
    baseline = prediction[f"{side}_expected_corners"]
    count = corners.team_corner_counts(row["statistics"]).get(team)
    if count is None or baseline is None:
        return "MISSING_COUNTER_OR_BASELINE"
    saved = row["forecasts"].get(side)
    if not saved:
        return "MISSING_FORECAST"
    expected = reconstruct_corner(row["minute"], prior, team, baseline, count)
    return compare_corner(saved, expected)


def reconstruct_corner(minute, prior, team, baseline, count):
    earlier = (
        SimpleNamespace(elapsed_minute=p["minute"], team_statistics=p["statistics"])
        for p in reversed(prior)
        if p["minute"] is not None
        and corners.MIN_RECENT_MINUTES
        <= minute - p["minute"]
        <= corners.MAX_RECENT_MINUTES
    )
    delta, minutes = corners.corner_window(earlier, team, count, minute)
    rate = (
        float(baseline) / corners.REGULATION_MINUTES * corners.PRIOR_MINUTES + delta
    ) / (corners.PRIOR_MINUTES + minutes)
    remaining = rate * (corners.REGULATION_MINUTES - minute)
    probability = corners.probability_of_at_least(
        corners.CORNER_THRESHOLD - count, remaining
    )
    return {
        "version": corners.MODEL_VERSION,
        "threshold": corners.CORNER_THRESHOLD,
        "baseline": float(baseline),
        "corners": count,
        "window_minutes": minutes,
        "window_corners": delta,
        "expected_remaining": remaining,
        "probability": probability,
    }


def compare_corner(saved, expected):
    if not all(key in saved for key in expected) or "recent_results" not in saved:
        return "MISSING_FORECAST_FIELDS"
    return (
        "MATCH"
        if same_forecast(saved, saved | expected, corners.qualifies_for_alert)
        else "DIFFERENCE"
    )


def market_check(row):
    status = window_status(
        row, ("1H", "2H"), corners.MIN_FORECAST_MINUTE, markets.MAX_MARKET_MINUTE
    )
    if status:
        return status
    market = row["market"]
    if not market:
        return "MISSING_SNAPSHOT"
    if market["status"] != "available":
        return "QUOTE_" + market["status"].upper()
    if not market["updated"] or market["minute"] is None:
        return "MISSING_QUOTE_CLOCK"
    age = datetime.fromisoformat(market["checked"]) - datetime.fromisoformat(
        market["updated"]
    )
    if (
        age.total_seconds() < 0
        or age > markets.MAX_QUOTE_AGE
        or abs(market["minute"] - row["minute"]) > 1
    ):
        return "DIFFERENCE"
    return check_candidate(market, markets.corner_scopes(row["forecasts"]))


def check_candidate(market, scopes):
    candidates = []
    missing = False
    for quote in market["quotes"]:
        scope = scopes.get(quote["scope"])
        if scope is None:
            missing = True
            continue
        score = markets.score_line(Decimal(quote["line"]), *scope)
        if score and markets.qualifies(quote | score):
            candidates.append(quote | score)
    if missing:
        return "MISSING_SCOPE"
    candidate = max(candidates, key=markets.expected_return, default={})
    if not same_forecast(market["candidate"], candidate, markets.qualifies):
        return "DIFFERENCE"
    return "MATCH" if candidate else "NO_CANDIDATE"


def card_counts(row):
    home, away = row["teams"]
    match = SimpleNamespace(
        home_team=SimpleNamespace(remote_id=home),
        away_team=SimpleNamespace(remote_id=away),
    )
    return cards.team_yellow_cards(
        SimpleNamespace(team_statistics=row["statistics"]), match=match
    )


def yellow_check(row, history, counts):
    saved = row["cards"]
    if saved and saved["version"] != "v3":
        return "LEGACY_VERSION"
    status = window_status(row, ("2H",), regimes.V3_START, regimes.V3_END)
    if status:
        return status
    if counts is None or not row["kickoff"]:
        return "MISSING_COUNTER_OR_KICKOFF"
    minute = row["minute"]
    prior = [
        (m, c)
        for t, m, c in history
        if t < row["captured"] and minute - regimes.WINDOW <= m <= minute
    ]
    return check_regime(minute, counts, prior, saved)


def check_regime(minute, counts, prior, saved):
    # Regime exclusions precede baseline scoring. Never query today's league totals.
    result = regimes.evaluate_regimes(minute, counts, prior, {})["V3"]
    if isinstance(result, str):
        if saved:
            return "DIFFERENCE"
        if result in {"NO_LOOKBACK", "NON_MONOTONIC"}:
            return "INSUFFICIENT_" + result
        return "INELIGIBLE_" + result
    if not saved:
        return "UNKNOWN_WORKER_SELECTION"
    # Recompute from the archived aggregate. Individual baseline values are unknown.
    remaining = cards.REGULATION_MINUTES - minute
    burst_rate = result["burst_cards"] / max(3, minute - result["lookback_minute"])
    league_rate = saved["average"] / cards.REGULATION_MINUTES
    expected = remaining * (
        (remaining * burst_rate + cards.PRIOR_MINUTES * league_rate)
        / (remaining + cards.PRIOR_MINUTES)
    )
    total = sum(counts)
    probabilities = {
        str(target): corners.probability_of_at_least(target - total, expected)
        for target in cards.TARGETS
        if target > total
    }
    if (
        saved["current"] != total
        or saved["quiet_minute"] != result["lookback_minute"]
        or saved["burst_cards"] != result["burst_cards"]
        or saved["remaining"] != expected
        or saved["probabilities"] != probabilities
    ):
        return "DIFFERENCE"
    return "MATCH"


def discrepancy(row, market, side, prior, prediction):
    detail = {
        "fixture": row["fixture"],
        "sample": row["id"],
        "market": market,
        "side": side,
    }
    if market == "corner_v1_sides":
        # Diagnostic only. Retain the original side and fail the comparison.
        opposite = row["teams"][1 if side == "home" else 0]
        detail["matches_opposite_team_counters"] = (
            corner_check(row, prior, prediction, side, opposite) == "MATCH"
        )
    return detail


def summarize(header, rows):
    totals = {key: Counter() for key in ("corner_v1_sides", "corner_v3", "yellow_v3")}
    sampled = set()
    common = []
    differences = []
    for match, group in groupby(rows, key=itemgetter("match")):
        prior = []
        history = []
        has_corner = has_yellow = False
        prediction = header["predictions"].get(str(match))
        for row in group:
            sampled.add(row["fixture"])
            has_corner |= bool(
                row["forecasts"] or (row["market"] and row["market"]["candidate"])
            )
            has_yellow |= bool(row["cards"])
            counts = card_counts(row)
            checks = [
                (
                    "corner_v1_sides",
                    side,
                    corner_check(row, prior, prediction, side, team),
                )
                for side, team in zip(SIDES, row["teams"], strict=True)
            ]
            checks.extend(
                [
                    ("corner_v3", None, market_check(row)),
                    ("yellow_v3", None, yellow_check(row, history, counts)),
                ]
            )
            for market, side, status in checks:
                totals[market][status] += 1
                if status == "DIFFERENCE":
                    differences.append(
                        discrepancy(row, market, side, prior, prediction)
                    )
            if counts and row["period"] == "2H" and row["minute"] is not None:
                history.append((row["captured"], row["minute"], counts))
            prior.append(row)
        if has_corner and has_yellow:
            common.append(row["fixture"])
    roster = header["roster"]
    cutoff = datetime.fromisoformat(header["cutoff"])
    absent = [r for r in roster if r["fixture_id"] not in sampled]
    return {
        "cutoff": header["cutoff"],
        "fixtures": len(sampled),
        "common_fixture_ids": sorted(common),
        "roster_size": len(roster),
        "unsampled_started": [
            r["fixture_id"]
            for r in absent
            if datetime.fromisoformat(r["kickoff"]) < cutoff
        ],
        "upcoming": [
            r["fixture_id"]
            for r in absent
            if datetime.fromisoformat(r["kickoff"]) >= cutoff
        ],
        "unknown": header["unknown"],
        "checks": totals,
        "differences": differences,
    }


def review(path):
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        header = json.loads(next(stream))
        # Collection is not executed during offline replay. Report its drift
        # separately while requiring identical scoring and eligibility code.
        archived = header["rules"].copy()
        current = rule_sources()
        collector_changed = archived.pop("live_match_monitor.py") != current.pop(
            "live_match_monitor.py"
        )
        if collector_changed and header["rules"]["live_match_monitor.py"] != (
            "9c4bec87e3b669c5e52cc4054e6ed877862de356f9ff1b42e613c2f670ee150d"
        ):
            msg = "Unrecognized historical collector."
            raise ValueError(msg)
        if header["version"] != VERSION or archived != current:
            msg = "Archive version or rule sources differ from this checkout."
            raise ValueError(msg)
        report = summarize(header, map(json.loads, stream))
    return {"sha256": digest(path), "collector_changed": collector_changed, **report}
