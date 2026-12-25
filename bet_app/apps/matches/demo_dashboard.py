"""Read-only S01 replay for Django admin."""

from datetime import UTC
from datetime import datetime
from datetime import timedelta

from django import forms

from .legacy_observation_normalization import normalize_legacy_detail
from .observation_normalization import normalize_fixture_detail
from .observation_replay import replay_observations
from .scenario_evaluation import DEFINITION_ID
from .scenario_evaluation import DEFINITION_REVISION
from .scenario_evaluation import AsOfContext
from .scenario_evaluation import FavoriteEvidence
from .scenario_evaluation import FavoriteStatus
from .scenario_evaluation import evaluate_trailing_favorite
from .scenario_evaluation import synthetic_consumers


class ReplayForm(forms.Form):
    fixture = forms.IntegerField(
        label="Provider fixture ID",
        min_value=1,
        max_value=2**31 - 1,
        required=False,
        help_text="Leave blank for the synthetic match.",
    )
    favorite = forms.ChoiceField(
        label="Assumed favorite",
        choices=[("unknown", "Unknown"), ("home", "Home"), ("away", "Away")],
    )


def synthetic_match():
    kickoff = datetime(2026, 12, 10, 18, tzinfo=UTC)
    for minute, home, away in [(54, 0, 0), (56, 0, 1), (58, 0, 1), (60, 1, 1)]:
        detail = {
            "fixture": {
                "id": 7,
                "date": kickoff.isoformat(),
                "status": {"short": "2H", "elapsed": minute},
            },
            "teams": {"home": {"id": 1}, "away": {"id": 2}},
            "goals": {"home": home, "away": away},
        }
        yield {
            "kind": "observation",
            **normalize_fixture_detail(
                detail,
                source={"run_id": "demo", "capture_id": minute},
                timing={
                    "finished_at": (
                        kickoff + timedelta(minutes=minute + 15)
                    ).isoformat()
                },
            ),
        }


def saved_observation(sample):
    match = sample.match
    detail = {**sample.fixture, "statistics": sample.team_statistics}
    fixture = dict(detail["fixture"])
    if fixture["id"] != match.remote_id:
        raise ValueError
    if not fixture.get("date") and match.kickoff:
        fixture["date"] = match.kickoff.isoformat()
    detail["fixture"] = fixture
    expected = {"home": match.home_team.remote_id, "away": match.away_team.remote_id}
    if not detail.get("teams"):
        detail["teams"] = {side: {"id": team} for side, team in expected.items()}
    if any(detail["teams"][side]["id"] != team for side, team in expected.items()):
        raise ValueError
    return normalize_legacy_detail(
        detail,
        run_id="admin",
        sample_id=sample.pk,
        captured_at=sample.captured_at.isoformat(),
    )


def evaluate_row(row, side):
    observation = row["observation"]
    result = {
        "sample": observation["source"]["capture_id"],
        "clock": observation["raw_clock"],
        "score": observation["score"],
        "reason": row["status"],
    }
    if row["status"] != "ACCEPTED":
        return result
    fixture_id = observation["fixture_key"]["fixture_id"]
    subject = observation["teams"]["away" if side == "away" else "home"]["team_id"]
    kickoff = observation["kickoff_utc"]
    evidence = FavoriteEvidence(fixture_id, FavoriteStatus.UNKNOWN)
    if side != "unknown" and kickoff:
        evidence = FavoriteEvidence(
            fixture_id,
            FavoriteStatus.TEAM,
            team_id=subject,
            evidence_id=f"demo-{fixture_id}-{side}",
            source="admin-simulation",
            revision="1",
            available_at=(
                datetime.fromisoformat(kickoff) - timedelta(minutes=1)
            ).isoformat(),
        )
    scenario = evaluate_trailing_favorite(
        AsOfContext.from_replay(row, evidence), subject
    )
    decisions = synthetic_consumers(scenario)
    return {**result, "decisions": decisions, "reason": scenario.reason}


def demo_context(params, samples):
    data = params.copy()
    data.setdefault("favorite", "unknown" if data.get("fixture") else "home")
    form = ReplayForm(data)
    context = {"form": form, "scenario": DEFINITION_ID, "revision": DEFINITION_REVISION}
    if not form.is_valid():
        return context
    fixture = form.cleaned_data["fixture"]
    observations = []
    invalid = []
    if fixture:
        history = (
            samples.filter(match__remote_id=fixture)
            .select_related("match__home_team", "match__away_team")
            .defer("player_statistics", "forecasts", "shadow_forecasts")
            .order_by("captured_at", "pk")
        )
        for sample in history.iterator():
            context["match"] = sample.match
            try:
                observations.append(saved_observation(sample))
            except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
                invalid.append(sample.pk)
        if "match" not in context:
            form.add_error("fixture", "No saved samples for this fixture.")
            return context
    else:
        context["match"] = "Synthetic match · Home vs Away"
        observations = list(synthetic_match())
    rows = [
        evaluate_row(row, form.cleaned_data["favorite"])
        for row in replay_observations(observations)
    ]
    return {**context, "rows": rows, "invalid": invalid}
