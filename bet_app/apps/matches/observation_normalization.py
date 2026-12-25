"""Normalize one recorded API-Football fixture detail observation."""

from datetime import UTC
from datetime import datetime
from decimal import Decimal
from decimal import InvalidOperation

PERIODS = {
    "TBD": "SCHEDULED",
    "NS": "SCHEDULED",
    "1H": "FIRST_HALF",
    "HT": "HALFTIME",
    "2H": "SECOND_HALF",
    "FT": "FULL_TIME",
    "ET": "OUT_OF_REGULATION",
    "BT": "OUT_OF_REGULATION",
    "P": "OUT_OF_REGULATION",
    "AET": "OUT_OF_REGULATION",
    "PEN": "OUT_OF_REGULATION",
}
METRICS = {
    "Corner Kicks": "corners",
    "Yellow Cards": "yellow_cards",
    "Red Cards": "red_cards",
    "Total Shots": "total_shots",
    "Shots on Goal": "shots_on_target",
    "Shots insidebox": "shots_inside_box",
    "Blocked Shots": "blocked_shots",
    "Fouls": "fouls",
    "expected_goals": "xg",
}
SIDES = ("home", "away")


def utc_timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        msg = "Observation timestamps must include a UTC offset."
        raise ValueError(msg)
    return parsed.astimezone(UTC).isoformat()


def nonnegative_int(value):
    return value if type(value) is int and value >= 0 else None


def positive_id(value):
    return nonnegative_int(value) or None


def decimal_string(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = Decimal(str(value))
    except InvalidOperation:
        return None
    return str(number) if number.is_finite() and number >= 0 else None


def observed_value(value, parse, field, flags):
    parsed = parse(value)
    if parsed is None:
        reason = "MISSING" if value is None else "INVALID"
        flags.append(f"{reason}_{field.upper()}")
    return parsed


def normalize_teams(detail, flags):
    ids = {
        side: positive_id((detail.get("teams") or {}).get(side, {}).get("id"))
        for side in SIDES
    }
    known_ids = {value for value in ids.values() if value is not None}
    if ids["home"] == ids["away"] and known_ids:
        msg = "Home and away cannot have the same provider team ID."
        raise ValueError(msg)
    by_id = {}
    for block in detail.get("statistics") or []:
        team_id = positive_id(block["team"].get("id"))
        if team_id not in known_ids or team_id in by_id:
            msg = "Statistics contain an unresolved or duplicate provider team ID."
            raise ValueError(msg)
        by_id[team_id] = {
            stat["type"]: stat.get("value") for stat in block.get("statistics", [])
        }

    teams = {}
    for side, team_id in ids.items():
        if team_id is None:
            flags.append(f"MISSING_{side.upper()}_TEAM_ID")
        if team_id not in by_id:
            flags.append(f"MISSING_{side.upper()}_STATISTICS")
        raw = by_id.get(team_id, {})
        teams[side] = {"team_id": team_id}
        for label, field in METRICS.items():
            parse = decimal_string if field == "xg" else nonnegative_int
            teams[side][field] = observed_value(
                raw.get(label), parse, f"{side}_{field}", flags
            )
    return teams


def normalize_fixture_detail(detail, *, source, timing):
    """Return a JSON-ready observation without mutating its recorded inputs."""
    fixture = detail["fixture"]
    fixture_id = positive_id(fixture.get("id"))
    if fixture_id is None:
        msg = "A fixture detail observation requires a positive fixture ID."
        raise ValueError(msg)
    flags = ["UNKNOWN_PROVIDER_AGE"]
    league = detail.get("league") or {}
    competition_id = positive_id(league.get("id"))
    season = positive_id(league.get("season"))
    if competition_id is None or season is None:
        flags.append("UNRESOLVED_COMPETITION_SEASON")
    clock = fixture.get("status") or {}
    period = PERIODS.get(clock.get("short"), "UNKNOWN")
    if period == "UNKNOWN":
        flags.append("UNKNOWN_PERIOD")
    elapsed = observed_value(
        clock.get("elapsed"), nonnegative_int, "elapsed_minute", flags
    )
    if clock.get("extra") is not None and nonnegative_int(clock["extra"]) is None:
        flags.append("INVALID_EXTRA_MINUTE")
    goals = detail.get("goals") or {}
    if period == "OUT_OF_REGULATION":
        goals = (detail.get("score") or {}).get("fulltime") or {}
    elif period == "UNKNOWN":
        goals = {}
    score = {
        side: observed_value(goals.get(side), nonnegative_int, f"{side}_score", flags)
        for side in SIDES
    }
    return {
        "contract_version": 1,
        "observation_id": f"api-football:{source['run_id']}:{source['capture_id']}",
        "fixture_key": {"provider": "api-football", "fixture_id": fixture_id},
        "competition_season": {"competition_id": competition_id, "season": season},
        "source": {"kind": "fixture_detail", **source},
        "kickoff_utc": utc_timestamp(fixture["date"]) if fixture.get("date") else None,
        "available_at_utc": utc_timestamp(timing["finished_at"]),
        "request_started_at_utc": (
            utc_timestamp(timing["started_at"]) if timing.get("started_at") else None
        ),
        "headers_received_at_utc": (
            utc_timestamp(timing["received_at"]) if timing.get("received_at") else None
        ),
        "provider_observed_at_utc": None,
        "period": period,
        "raw_clock": {
            "status": clock.get("short"),
            "elapsed": clock.get("elapsed"),
            "extra": clock.get("extra"),
        },
        "clock_precision": "minute" if elapsed is not None else "unknown",
        "score": score,
        "teams": normalize_teams(detail, flags),
        "quality_flags": flags,
    }
