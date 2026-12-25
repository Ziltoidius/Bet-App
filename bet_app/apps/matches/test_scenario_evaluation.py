from copy import deepcopy
from datetime import UTC
from datetime import datetime
from datetime import timedelta

import pytest

from .legacy_observation_normalization import normalize_legacy_detail
from .observation_normalization import normalize_fixture_detail
from .observation_replay import replay_observations
from .scenario_evaluation import AsOfContext
from .scenario_evaluation import FavoriteEvidence
from .scenario_evaluation import FavoriteStatus
from .scenario_evaluation import ScenarioStatus
from .scenario_evaluation import evaluate_trailing_favorite
from .scenario_evaluation import synthetic_consumers

KICKOFF = datetime(2026, 12, 10, 18, tzinfo=UTC)


def observation(capture_id, minute, score, *, counts=0, period="2H"):
    available = KICKOFF + timedelta(minutes=minute + capture_id)
    return {
        "kind": "observation",
        **normalize_fixture_detail(
            {
                "fixture": {
                    "id": 7,
                    "date": KICKOFF.isoformat(),
                    "status": {"short": period, "elapsed": minute},
                },
                "teams": {"home": {"id": 1}, "away": {"id": 2}},
                "goals": dict(zip(("home", "away"), score, strict=True)),
                "statistics": [
                    {
                        "team": {"id": team},
                        "statistics": [
                            {"type": "Fouls", "value": counts},
                            {"type": "Blocked Shots", "value": counts},
                        ],
                    }
                    for team in (1, 2)
                ],
            },
            source={"run_id": "synthetic", "capture_id": capture_id},
            timing={
                "started_at": available.isoformat(),
                "finished_at": available.isoformat(),
            },
        ),
    }


def favorite(status=FavoriteStatus.TEAM, team_id=1, available_at=None):
    return FavoriteEvidence(
        fixture_id=7,
        status=status,
        team_id=team_id,
        evidence_id="prematch-7",
        source="synthetic",
        revision="1",
        available_at=available_at or (KICKOFF - timedelta(minutes=10)).isoformat(),
    )


def context(row, evidence):
    return AsOfContext.from_replay(next(replay_observations([row])), evidence)


def test_shared_scenario_sequence_and_consumers():
    rows = [
        observation(1, 54, (0, 0)),
        observation(2, 56, (0, 1)),
        observation(3, 58, (0, 1)),
        observation(4, 60, (1, 1)),
    ]
    evaluations = [
        evaluate_trailing_favorite(AsOfContext.from_replay(row, favorite()), 1)
        for row in replay_observations([*rows, deepcopy(rows[1])])
    ]
    assert [result.status for result in evaluations] == [
        ScenarioStatus.FALSE,
        ScenarioStatus.TRUE,
        ScenarioStatus.TRUE,
        ScenarioStatus.FALSE,
    ]
    for result in evaluations:
        goals, corners = synthetic_consumers(result)
        assert goals.scenario is corners.scenario is result
        assert goals.status == corners.status


@pytest.mark.parametrize(
    ("evidence", "subject", "status"),
    [
        (favorite(FavoriteStatus.UNKNOWN, None), 1, ScenarioStatus.UNKNOWN),
        (favorite(FavoriteStatus.NONE, None), 1, ScenarioStatus.FALSE),
        (favorite(FavoriteStatus.TEAM, 2), 1, ScenarioStatus.FALSE),
        (favorite(FavoriteStatus.TEAM, 2), 2, ScenarioStatus.FALSE),
        (
            favorite(available_at=(KICKOFF + timedelta(seconds=1)).isoformat()),
            1,
            ScenarioStatus.UNKNOWN,
        ),
    ],
)
def test_evidence_boundaries(evidence, subject, status):
    result = evaluate_trailing_favorite(
        context(observation(1, 56, (0, 1)), evidence), subject
    )
    assert result.status == status


def test_away_favorite_missing_and_stale_scores():
    away = evaluate_trailing_favorite(
        context(observation(1, 56, (1, 0)), favorite(team_id=2)), 2
    )
    assert away.status == ScenarioStatus.TRUE
    missing = evaluate_trailing_favorite(
        context(observation(1, 56, (None, 0)), favorite()), 1
    )
    assert missing.status == ScenarioStatus.UNKNOWN
    stale_row = observation(1, 56, (0, 1))
    stale_row["quality_flags"].append("STALE_SCORE")
    stale = evaluate_trailing_favorite(context(stale_row, favorite()), 1)
    assert stale.status == ScenarioStatus.UNKNOWN
    assert {item.status for item in synthetic_consumers(stale)} == {"SKIPPED"}
    with pytest.raises(ValueError, match="fixture team identities"):
        evaluate_trailing_favorite(context(stale_row, favorite(team_id=3)), 1)


def test_frozen_context_purity_and_new_metric_windows():
    rows = [
        observation(1, 31, (0, 0), counts=0, period="1H"),
        observation(2, 34, (0, 1), counts=1, period="1H"),
        observation(3, 36, (0, 1), counts=3, period="1H"),
    ]
    trace = list(replay_observations(rows))
    earlier = AsOfContext.from_replay(trace[1], favorite())
    frozen = AsOfContext.from_replay(trace[2], favorite())
    first = evaluate_trailing_favorite(frozen, 1)
    evaluate_trailing_favorite(earlier, 1)
    rows[-1]["score"]["home"] = 2
    trace[-1]["windows"][0]["teams"]["home"]["fouls"]["delta"] = 999
    assert evaluate_trailing_favorite(frozen, 1) == first
    expected_delta = 3
    assert frozen.windows[0]["teams"]["home"]["fouls"]["delta"] == expected_delta
    assert (
        frozen.windows[0]["teams"]["home"]["blocked_shots"]["delta"] == expected_delta
    )
    with pytest.raises(TypeError):
        frozen.observation["score"]["home"] = 5


def test_late_observation_and_same_minute_score_correction():
    first = observation(1, 56, (0, 1))
    late = observation(4, 54, (0, 0))
    late["available_at_utc"] = (KICKOFF + timedelta(minutes=59)).isoformat()
    correction = observation(3, 56, (0, 0))
    correction["available_at_utc"] = (KICKOFF + timedelta(minutes=60)).isoformat()
    trace = list(replay_observations([first, late, correction]))
    assert trace[1]["status"] == "LATE_MATCH_CLOCK"
    results = [
        evaluate_trailing_favorite(AsOfContext.from_replay(row, favorite()), 1)
        for row in trace
        if row["status"] == "ACCEPTED"
    ]
    assert [r.status for r in results] == [ScenarioStatus.TRUE, ScenarioStatus.FALSE]


def test_legacy_detail_and_preexisting_normalized_rows():
    row = normalize_legacy_detail(
        {
            "fixture": {"id": 7, "status": {"short": "1H", "elapsed": 30}},
            "teams": {"home": {"id": 1}, "away": {"id": 2}},
            "goals": {"home": 0, "away": 0},
            "statistics": [],
        },
        run_id="legacy",
        sample_id=1,
        captured_at=(KICKOFF + timedelta(minutes=30)).isoformat(),
    )
    assert row["request_started_at_utc"] is None
    assert row["source"]["kind"] == "legacy_saved_sample"
    assert row["teams"]["home"]["fouls"] is None
    older = observation(1, 30, (0, 0), period="1H")
    older["teams"]["home"].pop("fouls")
    later = observation(2, 35, (0, 0), period="1H")
    result = list(replay_observations([older, later]))[-1]
    assert (
        result["windows"][0]["teams"]["home"]["fouls"]["status"] == "MISSING_ENDPOINT"
    )


@pytest.mark.parametrize(
    ("raw_phase", "earlier_minute", "invalid_minute", "extra"),
    [
        ("1H", 42, 47, None),
        ("1H", 42, 47, 0),
        ("1H", 42, 47, 2),
        ("2H", 87, 92, None),
        ("2H", 87, 92, 0),
        ("2H", 87, 92, 2),
        ("2H", 35, 40, None),
    ],
)
def test_out_of_bounds_clock_cannot_anchor_regulation_window(
    raw_phase, earlier_minute, invalid_minute, extra
):
    prior = observation(1, earlier_minute, (0, 0), period=raw_phase)
    invalid = observation(2, invalid_minute, (0, 0), period=raw_phase)
    invalid["raw_clock"]["extra"] = extra
    result = list(replay_observations([prior, invalid]))[-1]
    assert result["status"] == "INELIGIBLE_MATCH_CLOCK"
    assert result["observation"] == invalid
    assert {w["status"] for w in result["windows"]} == {"INELIGIBLE_CLOCK"}


@pytest.mark.parametrize(("phase", "anchor", "end"), [("1H", 40, 45), ("2H", 85, 90)])
@pytest.mark.parametrize("extra", [None, 0])
def test_nominal_half_boundary_is_eligible(phase, anchor, end, extra):
    rows = [
        observation(1, anchor, (0, 0), counts=0, period=phase),
        observation(2, end, (0, 0), counts=2, period=phase),
    ]
    rows[-1]["raw_clock"]["extra"] = extra
    result = list(replay_observations(rows))[-1]
    assert result["status"] == "ACCEPTED"
    assert result["windows"][0]["status"] == "ANCHORED"


@pytest.mark.parametrize(("phase", "anchor", "end"), [("1H", 40, 45), ("2H", 85, 90)])
def test_known_stoppage_stays_visible_without_window(phase, anchor, end):
    rows = [
        observation(1, anchor, (0, 0), period=phase),
        observation(2, end, (0, 0), period=phase),
    ]
    rows[-1]["raw_clock"]["extra"] = 2
    result = list(replay_observations(rows))[-1]
    assert result["status"] == "ACCEPTED"
    assert result["observation"]["raw_clock"]["extra"] == rows[-1]["raw_clock"]["extra"]
    assert result["windows"][0]["status"] == "INELIGIBLE_CLOCK"


def test_invalid_clock_does_not_poison_next_valid_observation():
    anchor = observation(1, 40, (0, 0), counts=1, period="1H")
    invalid = observation(2, 47, (0, 0), counts=10, period="1H")
    corrected = observation(3, 45, (0, 0), counts=3, period="1H")
    corrected["available_at_utc"] = (KICKOFF + timedelta(minutes=51)).isoformat()
    trace = list(replay_observations([anchor, invalid, corrected]))
    assert [row["status"] for row in trace] == [
        "ACCEPTED",
        "INELIGIBLE_MATCH_CLOCK",
        "ACCEPTED",
    ]
    assert trace[-1]["windows"][0]["teams"]["home"]["fouls"] == {
        "status": "AVAILABLE",
        "delta": 2,
    }


@pytest.mark.parametrize("phase", ["ET", "BT", "P", "AET", "PEN"])
def test_extra_time_and_shootouts_are_out_of_regulation(phase):
    row = observation(1, 100, (1, 1), period=phase)
    result = next(replay_observations([row]))
    assert result["observation"]["period"] == "OUT_OF_REGULATION"
    assert {window["status"] for window in result["windows"]} == {"INELIGIBLE_CLOCK"}
