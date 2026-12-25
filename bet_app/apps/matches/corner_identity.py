"""Bind side-specific corner inputs to ordered provider team IDs."""

from .models import MatchAnalysisSnapshot


def match_teams(match):
    return {"home": match.home_team.remote_id, "away": match.away_team.remote_id}


def provider_teams(fixture):
    try:
        teams = {side: fixture["teams"][side]["id"] for side in ("home", "away")}
    except (KeyError, TypeError):
        return None
    if any(type(value) is not int or value <= 0 for value in teams.values()):
        return None
    return teams


def corner_identity(match, fixture):
    expected = match_teams(match)
    reported = provider_teams(fixture)
    kinds = MatchAnalysisSnapshot.Kind
    predictions = match.analysis_snapshots.filter(
        kind__in=[kinds.PREDICTION, kinds.PREDICTION_V2]
    )
    pinned = {p.kind: p.baseline_evidence.get("team_ids") for p in predictions}
    reasons = {}
    for kind, teams in pinned.items():
        if reported is None:
            reasons[kind] = "MISSING_PROVIDER_TEAMS"
        elif reported != expected:
            reasons[kind] = "PROVIDER_TEAM_MISMATCH"
        elif teams is None:
            reasons[kind] = "UNPINNED_PREDICTION"
        elif teams != expected:
            reasons[kind] = "PREDICTION_TEAM_MISMATCH"
    return {"match": expected, "predictions": pinned, "blocked": reasons}
