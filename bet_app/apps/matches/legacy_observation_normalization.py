"""Adapt archived legacy observations to the shared P1 observation format."""

from .observation_normalization import SIDES
from .observation_normalization import normalize_fixture_detail


def archived_team_id(value):
    if isinstance(value, str) and value.isascii() and value.isdigit():
        return int(value)
    return value


def normalize_legacy_detail(detail, *, run_id, sample_id, captured_at):
    """Legacy availability is the saved-row timestamp; request timing is unknown."""
    result = normalize_fixture_detail(
        detail,
        source={
            "kind": "legacy_saved_sample",
            "run_id": run_id,
            "capture_id": sample_id,
        },
        timing={"finished_at": captured_at},
    )
    result["quality_flags"].append("LEGACY_ASSEMBLED_OBSERVATION")
    return {"kind": "observation", **result}


def normalize_legacy_export(fixtures, run_id):
    """Read the approved grouped sanitized legacy export, excluding final results."""
    for fixture in fixtures:
        for sample in fixture["samples"]:
            score = sample.get("score")
            goals = (
                dict(zip(SIDES, score, strict=True))
                if isinstance(score, list) and len(score) == len(SIDES)
                else {}
            )
            detail = {
                "fixture": {
                    "id": fixture["fixture_id"],
                    "date": fixture.get("kickoff"),
                    "status": {
                        "short": sample.get("phase"),
                        "elapsed": sample.get("elapsed_minute"),
                        "extra": sample.get("extra"),
                    },
                },
                "league": {
                    "id": fixture.get("league_id"),
                    "season": fixture.get("season"),
                },
                "teams": {
                    side: {"id": archived_team_id(sample.get(f"{side}_team_id"))}
                    for side in ("home", "away")
                },
                "goals": goals,
                "statistics": [
                    {
                        "team": {"id": archived_team_id(team["team_id"])},
                        "statistics": [
                            {"type": label, "value": value}
                            for label, value in team["counts"].items()
                        ],
                    }
                    for team in sample["teams"]
                ],
            }
            yield normalize_legacy_detail(
                detail,
                run_id=run_id,
                sample_id=sample["sample_id"],
                captured_at=sample["captured_at"],
            )
