"""Run one trace inside a rollback-only in-memory database."""

from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from django.db import connection
from django.db import transaction

from bet_app.apps.matches import corner_markets
from bet_app.apps.matches import yellow_card_regimes
from bet_app.apps.matches.corner_forecast import MIN_FORECAST_MINUTE
from bet_app.apps.matches.corner_forecast import REGULATION_MINUTES
from bet_app.apps.matches.corner_forecast import qualifies_for_alert
from bet_app.apps.matches.demo_dashboard import evaluate_row
from bet_app.apps.matches.goal_opportunities import decide
from bet_app.apps.matches.goal_opportunities import expire_goal_candidates
from bet_app.apps.matches.goal_opportunities import set_goal_policy
from bet_app.apps.matches.goal_rules import evaluate_rules
from bet_app.apps.matches.legacy_observation_normalization import (
    normalize_legacy_detail,
)
from bet_app.apps.matches.models import GoalOpportunity
from bet_app.apps.matches.models import GoalPolicyRevision
from bet_app.apps.matches.models import GoalSample
from bet_app.apps.matches.observation_normalization import SIDES
from bet_app.apps.matches.observation_replay import regulation_minute
from bet_app.apps.matches.observation_replay import replay_observations
from bet_app.apps.matches.parity_replay import reconstruct_corner
from bet_app.apps.matches.yellow_cards import alert_target

# See P4 identity investigation. These archived sides cannot be verified.
UNVERIFIED_FIXTURES = {1654478}


def initialize():
    if connection.vendor != "sqlite" or connection.settings_dict["NAME"] != ":memory:":
        msg = "The simulator requires a private in-memory SQLite database."
        raise RuntimeError(msg)
    with connection.schema_editor() as schema:
        for model in (GoalPolicyRevision, GoalSample, GoalOpportunity):
            schema.create_model(model)


def normalize(row):
    detail = {
        "fixture": {
            "id": row["fixture"],
            "date": row["kickoff"],
            "status": {
                "short": row["period"],
                "elapsed": row["minute"],
                "extra": row.get("extra"),
            },
        },
        "teams": {
            side: {"id": team} for side, team in zip(SIDES, row["teams"], strict=True)
        },
        "goals": row["score"],
        "statistics": row["statistics"],
    }
    return normalize_legacy_detail(
        detail, run_id="sim", sample_id=row["id"], captured_at=row["captured"]
    )


def decision(status, reason):
    return {"status": status, "reason": reason}


def corner_rules(row, prior, obs):
    skip = decision("SKIPPED", "Outside window")
    minute = regulation_minute(obs)
    if minute is None or not MIN_FORECAST_MINUTE <= minute < REGULATION_MINUTES:
        return skip, skip
    if (
        row["provider"] != row["teams"]
        or row["fixture"] in UNVERIFIED_FIXTURES
        or (row.get("corner_identity") or {}).get("blocked", {}).get("prediction")
    ):
        blocked = decision("BLOCKED", "Unverified team identity")
        return blocked, blocked
    forecasts = {}
    for side, team in zip(SIDES, row["teams"], strict=True):
        baseline = row["forecasts"].get(side)
        count = obs["teams"][side]["corners"]
        if baseline and count is not None:
            forecasts[side] = {
                **baseline,
                **reconstruct_corner(minute, prior, team, baseline["baseline"], count),
            }
    matched = [side for side, f in forecasts.items() if qualifies_for_alert(f)]
    summary = " · ".join(
        f"{side.title()} {f['probability']:.0%}" for side, f in forecasts.items()
    )
    first = (
        decision("MATCHED" if matched else "REJECTED", f"5+ corners · {summary}")
        if forecasts
        else decision("SKIPPED", "Missing forecast inputs")
    )
    market = row.get("market")
    if (
        not market
        or market["status"] != "available"
        or minute > corner_markets.MAX_MARKET_MINUTE
    ):
        return first, decision("SKIPPED", "No eligible quote")
    scopes = corner_markets.corner_scopes(forecasts)
    picks = []
    for quote in market["quotes"]:
        scope = quote["scope"]
        if scope in scopes:
            score = corner_markets.score_line(Decimal(quote["line"]), *scopes[scope])
            if score and corner_markets.qualifies(quote | score):
                picks.append(quote | score)
    if not picks:
        return first, decision("REJECTED", "No qualifying line")
    best = max(picks, key=corner_markets.expected_return)
    return first, decision(
        "MATCHED",
        f"{best['scope'].title()} over {best['line']} · "
        f"{best['probability']:.0%} @ {best['decimal_odds']}",
    )


def yellow_rule(obs, history):
    minute = regulation_minute(obs)
    counts = tuple(obs["teams"][side]["yellow_cards"] for side in SIDES)
    if minute is None or obs["period"] != "SECOND_HALF" or None in counts:
        return decision("SKIPPED", "Requires second-half counters")
    result = yellow_card_regimes.evaluate_regimes(minute, counts, history, {})["V3"]
    history.append((minute, counts))
    if isinstance(result, str):
        return decision(
            "SKIPPED"
            if result in {"NO_LOOKBACK", "OUTSIDE_WINDOW", "NON_MONOTONIC"}
            else "REJECTED",
            result,
        )
    target = alert_target(
        result["probabilities"], minimum=yellow_card_regimes.v3_threshold(minute)
    )
    return decision(
        "MATCHED" if target else "REJECTED",
        f"{target}+ cards · League fallback" if target else "Below threshold",
    )


def run(rows, favorite):
    if connection.settings_dict["NAME"] != ":memory:":
        raise RuntimeError
    with transaction.atomic():
        frames = trace(rows, favorite)
        transaction.set_rollback(True)
    return frames


def trace(rows, favorite):
    policy = set_goal_policy(enabled=True)
    previous = None
    prior = []
    history = []
    frames = []
    sources = {r["id"]: r for r in rows}
    for item in replay_observations(map(normalize, rows)):
        obs = item["observation"]
        row = sources[obs["source"]["capture_id"]]
        now = datetime.fromisoformat(row["captured"])
        rules = evaluate_rules(item)
        expired = expire_goal_candidates(now)
        action, reason = "skip", item["status"]
        minute = regulation_minute(obs)
        if item["status"] == "ACCEPTED" and minute is not None:
            sample = GoalSample.objects.create(
                fixture_id=row["fixture"],
                captured_at=now,
                minute=minute,
                observation=obs,
            )
            _, action, reason = decide(policy, sample, previous, rules, now)
            previous = SimpleNamespace(sample=sample)
        if expired and action in {"skip", "suppress"}:
            action, reason = "expired", "TTL_EXPIRED"
        scenario = evaluate_row(item, favorite)
        status = (
            scenario["decisions"][0].status if scenario.get("decisions") else "SKIPPED"
        )
        rules["Trailing favorite"] = decision(status, scenario["reason"])
        rules["Corner V1"], rules["Corner V3"] = corner_rules(row, prior, obs)
        rules["Yellow cards V3"] = yellow_rule(obs, history)
        prior.append(row)
        frames.append(
            {
                "minute": row["minute"],
                "period": row["period"],
                "capture": row["id"],
                "captured_at": row["captured"],
                "score": obs["score"],
                "stats": obs["teams"],
                "rules": rules,
                "action": action,
                "reason": reason,
            }
        )
    return frames
