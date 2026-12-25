"""Replay frozen weekly research cohorts without sending alerts."""

import json
from collections import Counter
from collections import defaultdict
from datetime import date
from datetime import datetime
from datetime import time
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Prefetch

from .demo_dashboard import saved_observation
from .fixture_refresh import SCHEDULE_TIMEZONE
from .models import CornerAlert
from .models import Match
from .models import YellowCardAlert
from .observation_replay import HALF_MINUTE_BOUNDS
from .observation_replay import metric_delta
from .observation_replay import regulation_minute
from .observation_replay import replay_observations
from .scenario_evaluation import AsOfContext
from .scenario_evaluation import FavoriteEvidence
from .scenario_evaluation import FavoriteStatus
from .scenario_evaluation import ScenarioStatus
from .scenario_evaluation import evaluate_trailing_favorite

WINDOW_MINUTES = 10
MIN_SHOTS = 4


def cohort_directory():
    return settings.BASE_DIR / "db_dumps"


def cohort_path(monday):
    return cohort_directory() / f"alert-week-{monday.isoformat()}.json"


def frozen_favorite(match, entry):
    if entry is None:
        return None
    fixture = entry["fixture"]
    fit = entry["fit"]
    if not fit or not fit["home_history_count"] or not fit["away_history_count"]:
        return None
    if (fixture["home_team_id"], fixture["away_team_id"]) != (
        match.home_team.remote_id,
        match.away_team.remote_id,
    ) or match.kickoff != datetime.fromisoformat(fixture["kickoff"]):
        return None
    prediction = fit["expectation"]
    if prediction["home_goals"] == prediction["away_goals"]:
        return None
    side = "home" if prediction["home_goals"] > prediction["away_goals"] else "away"
    return side, FavoriteEvidence(
        match.remote_id,
        FavoriteStatus.TEAM,
        team_id=fixture[f"{side}_team_id"],
        evidence_id=prediction["evidence_id"],
        source=fit["fit_version"],
        revision="1",
        available_at=prediction["available_at"],
    )


def pressure(row, anchors, favorite):
    observation = row["observation"]
    minute = regulation_minute(observation)
    if minute is None or minute > HALF_MINUTE_BOUNDS[observation["period"]][1] - 12:
        return "Outside horizon"
    if favorite is None:
        return "Missing pre-match evidence"
    side, evidence = favorite
    scenario = evaluate_trailing_favorite(
        AsOfContext.from_replay(row, evidence), evidence.team_id
    )
    if scenario.status != ScenarioStatus.TRUE:
        return scenario.reason
    score = observation["score"]
    if abs(score["home"] - score["away"]) != 1:
        return "Deficit exceeds one"
    return spread_evidence(row, anchors, side)


def spread_evidence(row, anchors, side):
    observation = row["observation"]
    minute = regulation_minute(observation)
    window = next(
        item for item in row["windows"] if item["target_minutes"] == WINDOW_MINUTES
    )
    if window["status"] != "ANCHORED":
        return "Missing ten-minute anchor"
    shots = window["teams"][side]["total_shots"]["delta"]
    if shots is None:
        return "Missing or corrected shots"
    if shots < MIN_SHOTS:
        return "Low shot volume"
    boundaries = [
        anchors.get((observation["period"], minute - offset))
        for offset in (10, 6, 4, 0)
    ]
    counts = [
        point["teams"][side]["total_shots"] if point else None for point in boundaries
    ]
    if None in counts:
        return "Missing spread boundary or shots"
    if counts[1] <= counts[0] or counts[3] <= counts[2]:
        return "Shots concentrated"
    return window["teams"]


def observed_outcome(trace, index, side, metric):
    start = trace[index]["observation"]
    minute = regulation_minute(start)
    if minute is None or minute > HALF_MINUTE_BOUNDS[start["period"]][1] - 12:
        return "Ungraded"
    interval = [start]
    for row in trace[index + 1 :]:
        if row["status"] != "ACCEPTED":
            continue
        point = row["observation"]
        if point["period"] != start["period"]:
            break
        clock = regulation_minute(point)
        if clock is None or clock > minute + 10:
            break
        interval.append(point)
        if clock == minute + 10:
            change = metric_delta(interval, side, metric)["delta"]
            if change is None:
                break
            return "Hit" if change > 0 else "Miss"
    return "Ungraded"


MARKETS = {
    "corners": ("CORNER_EQUALIZER v1", "blocked_shots", 2),
    "yellow_cards": ("YELLOW_DEFENDING v1", "fouls", 4),
}


def sample_trace(samples, reasons):
    observations = []
    for sample in samples:
        try:
            observations.append(saved_observation(sample))
        except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
            reasons["Invalid sample"] += 1
    return list(replay_observations(observations))


def market_sides(favorite):
    if favorite is None:
        return {"corners": None, "yellow_cards": None}
    attacking = favorite[0]
    return {
        "corners": attacking,
        "yellow_cards": "away" if attacking == "home" else "home",
    }


def compare_fixture(match, entry, samples, legacy, reasons):
    favorite = frozen_favorite(match, entry)
    sides = market_sides(favorite)
    trace = sample_trace(samples, reasons)
    anchors = {}
    fired = set()
    for index, row in enumerate(trace):
        observation = row["observation"]
        sample_id = observation["source"]["capture_id"]
        minute = regulation_minute(observation)
        if row["status"] == "ACCEPTED":
            anchors[observation["period"], minute] = observation
            evidence = pressure(row, anchors, favorite)
        else:
            evidence = row["status"]
        if isinstance(evidence, str):
            reasons[evidence] += 1
        for market, (strategy, metric, threshold) in MARKETS.items():
            side = sides[market]
            triggers = legacy.get((sample_id, market), [])
            signal = False
            if isinstance(evidence, dict) and market not in fired:
                delta = evidence[side][metric]["delta"]
                if delta is None:
                    reasons[f"Missing or corrected {metric}"] += 1
                elif delta >= threshold:
                    fired.add(market)
                    signal = True
                else:
                    reasons[f"Below {metric} threshold"] += 1
            if not triggers and not signal:
                continue
            outcome = "Ungraded"
            if side and row["status"] == "ACCEPTED":
                outcome = observed_outcome(trace, index, side, market)
            yield {
                "match": match,
                "sample": sample_id,
                "minute": minute,
                "market": market,
                "strategy": strategy if signal else "",
                "legacy": triggers,
                "side": side,
                "outcome": outcome,
            }


def legacy_triggers(matches):
    triggers = defaultdict(list)
    for alert in CornerAlert.objects.filter(match__in=matches):
        triggers[alert.sample_id, "corners"].append(
            f"Corners {alert.version} · {alert.side} {alert.threshold}+"
        )
    for alert in YellowCardAlert.objects.filter(match__in=matches).select_related(
        "forecast"
    ):
        triggers[alert.forecast.sample_id, "yellow_cards"].append(
            f"Cards {alert.forecast.version} · match {alert.target}+"
        )
    return triggers


def summarize(rows):
    for market, (strategy, _, _) in MARKETS.items():
        for key, label in (
            ("strategy", strategy),
            ("legacy", f"Legacy {market.replace('_', ' ')}"),
        ):
            selected = [item for item in rows if item["market"] == market and item[key]]
            counts = Counter(item["outcome"] for item in selected)
            yield {
                "label": label,
                "events": len(selected),
                "fixtures": len({item["match"].pk for item in selected}),
                "hit": counts["Hit"],
                "miss": counts["Miss"],
                "unknown": counts["Ungraded"],
            }


def weekly_comparison(week, samples):
    weeks = sorted(
        (
            path.stem.removeprefix("alert-week-")
            for path in cohort_directory().glob("alert-week-????-??-??.json")
        ),
        reverse=True,
    )
    if not weeks:
        return {}
    if week not in weeks:
        week = weeks[0]
    monday = date.fromisoformat(week)
    cohort = json.loads(cohort_path(monday).read_text())
    zone = ZoneInfo(SCHEDULE_TIMEZONE)
    freeze_day = min(
        (
            datetime.fromisoformat(item["fit"]["expectation"]["available_at"])
            .astimezone(zone)
            .date()
            for item in cohort.values()
            if item["fit"]
        ),
        default=monday,
    )
    start = datetime.combine(freeze_day, time.min, tzinfo=zone)
    stop = datetime.combine(monday + timedelta(days=7), time.min, tzinfo=zone)
    # Include every captured match, even if it was absent at the pre-match freeze.
    captured_ids = (
        samples.filter(captured_at__gte=start, captured_at__lt=stop)
        .order_by()
        .values_list("match__remote_id", flat=True)
        .distinct()
    )
    fixture_ids = {int(key) for key in cohort}.union(captured_ids)
    matches = (
        Match.objects.filter(remote_id__in=fixture_ids)
        .select_related("home_team", "away_team")
        .order_by("kickoff", "remote_id")
    )
    legacy = legacy_triggers(matches)
    reasons = Counter()
    rows = []
    covered = 0
    latest = None
    history_query = samples.defer(
        "forecasts", "shadow_forecasts", "player_statistics"
    ).order_by("captured_at", "pk")
    histories = Prefetch("live_samples", queryset=history_query, to_attr="history")
    for match in matches.prefetch_related(histories):
        history = match.history
        if not history:
            continue
        captured = history[-1].captured_at
        latest = max(latest, captured) if latest else captured
        covered += 1
        rows.extend(
            compare_fixture(
                match, cohort.get(str(match.remote_id)), history, legacy, reasons
            )
        )
    return {
        "weeks": weeks,
        "week": week,
        "total": len(fixture_ids),
        "covered": covered,
        "latest": latest,
        "rows": rows,
        "summary": list(summarize(rows)),
        "reasons": reasons.most_common(),
    }
