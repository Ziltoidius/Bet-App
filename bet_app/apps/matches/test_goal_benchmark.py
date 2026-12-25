from dataclasses import replace
from datetime import UTC
from datetime import datetime
from datetime import timedelta

import pytest

from .goal_baselines import PrematchExpectation
from .goal_baselines import half_point_line
from .goal_baselines import linear_goal_prediction
from .goal_baselines import poisson_probabilities
from .goal_baselines import settle_goal_prediction
from .goal_benchmark import benchmark_slots
from .goal_comparison import paired_fixture
from .goal_comparison import summarize
from .goal_empirical import MIN_FIXTURES
from .goal_empirical import ScoringHistory
from .goal_empirical import empirical_goal_prediction
from .goal_prematch_history import HistoricalResult
from .goal_prematch_history import fit_prematch_expectation
from .observation_normalization import normalize_fixture_detail

KICKOFF = datetime(2026, 12, 10, 18, tzinfo=UTC)


def observed(capture_id, minute, *, phase="2H", score=(0, 1), available_minute=None):
    available = KICKOFF + timedelta(
        minutes=(
            available_minute if available_minute is not None else minute + capture_id
        )
    )
    return {
        "kind": "observation",
        **normalize_fixture_detail(
            {
                "fixture": {
                    "id": 7,
                    "date": KICKOFF.isoformat(),
                    "status": {"short": phase, "elapsed": minute},
                },
                "teams": {"home": {"id": 1}, "away": {"id": 2}},
                "goals": dict(zip(("home", "away"), score, strict=True)),
            },
            source={"run_id": "synthetic", "capture_id": capture_id},
            timing={
                "started_at": available.isoformat(),
                "finished_at": available.isoformat(),
            },
        ),
    }


def expectation(available_at=None):
    return PrematchExpectation(
        fixture_id=7,
        home_goals=1.5,
        away_goals=1.2,
        evidence_id="synthetic-prematch",
        available_at=available_at or (KICKOFF - timedelta(minutes=1)).isoformat(),
    )


@pytest.mark.parametrize("expected", [0, 0.00001, 0.4, 2.7, 10, 1000])
def test_poisson_bounds_complement_and_line_monotonicity(expected):
    pairs = [poisson_probabilities(needed, expected) for needed in range(1, 9)]
    for over, under in pairs:
        assert 0 <= over <= 1
        assert 0 <= under <= 1
        assert over + under == pytest.approx(1)
    overs = [over for over, _ in pairs]
    assert overs == sorted(overs, reverse=True)


def test_small_expected_goal_tail_preserves_probability():
    over, under = poisson_probabilities(2, 0.000001)
    assert over == pytest.approx(0.0000000000005, rel=0.00001, abs=0)
    assert under == pytest.approx(1 - over)


def test_model_a_freezes_line_and_uses_nominal_remaining_time():
    prediction = linear_goal_prediction(observed(1, 60), expectation(), "1.5")
    assert prediction.status == "PREDICTED"
    assert prediction.expected_remaining == pytest.approx(0.9)
    assert prediction.over_probability == pytest.approx(
        poisson_probabilities(1, 0.9)[0]
    )
    assert prediction.line == "1.5"
    assert prediction.market_type == "total_goals"
    assert prediction.evidence_id == "synthetic-prematch"
    later = linear_goal_prediction(observed(2, 80), expectation(), "1.5")
    assert later.over_probability < prediction.over_probability
    assert (
        settle_goal_prediction(
            prediction, fixture_id=7, provider_status="FT", final_home=1, final_away=1
        )
        == "OVER"
    )
    assert (
        settle_goal_prediction(
            prediction, fixture_id=7, provider_status="FT", final_home=0, final_away=1
        )
        == "UNDER"
    )
    assert (
        settle_goal_prediction(
            prediction, fixture_id=7, provider_status="AET", final_home=1, final_away=1
        )
        is None
    )


@pytest.mark.parametrize("value", ["2", "2.25", "NaN", "Infinity", "-0.5"])
def test_unsupported_lines(value):
    with pytest.raises(ValueError, match="positive half-point"):
        half_point_line(value)


def test_late_history_settled_and_ineligible_states():
    live = observed(1, 60)
    future = expectation((KICKOFF + timedelta(minutes=1)).isoformat())
    assert linear_goal_prediction(live, future, "1.5").status == "PREMATCH_UNAVAILABLE"
    assert linear_goal_prediction(live, None, "1.5").status == "PREMATCH_UNAVAILABLE"
    settled = linear_goal_prediction(live, expectation(), "0.5")
    assert settled.status == "SETTLED_LINE"
    assert settled.over_probability is None
    assert (
        linear_goal_prediction(observed(2, 90), expectation(), "1.5").status
        == "INELIGIBLE_CLOCK"
    )
    missing = observed(2, 70, score=(0, None))
    assert (
        linear_goal_prediction(missing, expectation(), "1.5").status
        == "SCORE_UNAVAILABLE"
    )


def test_benchmark_slots_first_available_and_missed():
    rows = [
        observed(1, 11, phase="1H"),
        observed(2, 12, phase="1H"),
        observed(3, 17, phase="1H"),
        observed(4, 45, phase="HT"),
        observed(5, 45, phase="2H"),
        observed(6, 60, score=(0, None)),
        observed(7, 61),
        observed(8, 61, score=(1, 1)),
    ]
    missed_fixture = 8
    results = list(benchmark_slots(rows, [missed_fixture]))
    assert results == list(benchmark_slots(reversed(rows), [missed_fixture]))
    slots = {(slot.fixture_id, slot.target_minute): slot for slot, _ in results}
    assert slots[7, 10].observation_id == rows[0]["observation_id"]
    assert slots[7, 15].status == "MISSED"
    assert slots[7, 45].status == "MISSED"
    assert slots[7, 60].observation_id == rows[6]["observation_id"]
    assert all(
        slot.status == "MISSED"
        for slot, _ in results
        if slot.fixture_id == missed_fixture
    )


def test_gap_only_fixture_still_has_all_slots():
    gap = {
        "kind": "gap",
        "source": {"run_id": "test", "capture_id": 1},
        "request_started_at": KICKOFF.isoformat(),
        "fixture_id": 9,
        "reason": "URLError",
    }
    results = list(benchmark_slots([gap]))
    assert len(results) == len(range(10, 90, 5))
    assert all(slot.status == "MISSED" and row is None for slot, row in results)


def test_as_of_fit_excludes_late_results_and_target_outcome():
    target = HistoricalResult(
        7, 140, 2026, 1, 2, KICKOFF.isoformat(), KICKOFF.isoformat(), "FT", 1, 1
    )
    prior = [
        HistoricalResult(
            idx,
            140,
            2026,
            1,
            2,
            (KICKOFF - timedelta(days=idx)).isoformat(),
            (KICKOFF - timedelta(days=idx) + timedelta(hours=2)).isoformat(),
            "FT",
            2,
            1,
        )
        for idx in range(10, 15)
    ]
    cutoff = (KICKOFF - timedelta(seconds=1)).isoformat()
    result = fit_prematch_expectation(target, prior, cutoff)
    late = replace(
        prior[0], available_at=KICKOFF.isoformat(), fixture_id=99, home_goals=99
    )
    revised_target = replace(target, home_goals=20, away_goals=25)
    assert result == fit_prematch_expectation(
        revised_target, [*reversed(prior), late], cutoff
    )
    assert result.expectation.home_goals == pytest.approx(2)
    assert result.expectation.away_goals == pytest.approx(1)
    assert fit_prematch_expectation(target, prior[:2], cutoff) is None


def historical_sample(idx, score=(0, 1)):
    kickoff = KICKOFF - timedelta(days=2)
    result = HistoricalResult(
        idx,
        140,
        2026,
        1,
        2,
        kickoff.isoformat(),
        (kickoff + timedelta(hours=2)).isoformat(),
        "FT",
        1,
        1,
    )
    sample = observed(idx, 60, score=score)
    sample["fixture_key"]["fixture_id"] = idx
    sample["kickoff_utc"] = result.kickoff
    sample["available_at_utc"] = (kickoff + timedelta(minutes=75)).isoformat()
    for team in sample["teams"].values():
        team["red_cards"] = 0
    return result, sample


def test_empirical_history_is_time_and_fixture_safe():
    history = ScoringHistory()
    live = observed(1, 60)
    for idx in range(100, 100 + MIN_FIXTURES - 1):
        result, sample = historical_sample(idx)
        history.add_fixture(result, [sample, sample])
    for idx, attrs in [
        (501, {"available_at": KICKOFF.isoformat()}),
        (502, {"provider_status": "AET"}),
        (7, {}),
    ]:
        result, sample = historical_sample(idx)
        history.add_fixture(replace(result, **attrs), [sample])
    result, sample = historical_sample(503)
    history.add_fixture(result, [{**sample, "score": {"home": 3, "away": 0}}, sample])
    prediction, fit = empirical_goal_prediction(live, expectation(), "1.5", history)
    assert prediction.status == "INSUFFICIENT_SCORING_HISTORY"
    assert prediction.over_probability is None
    assert fit.fixtures == MIN_FIXTURES - 1
    result, sample = historical_sample(504)
    history.add_fixture(result, [sample])
    prediction, fit = empirical_goal_prediction(live, expectation(), "2.5", history)
    assert fit.fixtures == MIN_FIXTURES
    assert fit.pooled_share == pytest.approx(0.5)
    assert prediction.expected_remaining == pytest.approx(1.35)
    assert prediction.over_probability == pytest.approx(
        poisson_probabilities(2, 1.35)[0]
    )
    assert history.exposure(observed(1, 61)).fixtures == 0
    assert (
        empirical_goal_prediction(live, None, "1.5", history)[0].status
        == "PREMATCH_UNAVAILABLE"
    )


def test_context_shrinkage_and_paired_metrics():
    history = ScoringHistory()
    results = []
    for idx in range(100, 100 + 2 * MIN_FIXTURES):
        score = (0, 1) if idx % 2 else (0, 0)
        result, sample = historical_sample(idx, score)
        history.add_fixture(result, [sample])
        results.append(result)
    live = observed(1, 60)
    for team in live["teams"].values():
        team["red_cards"] = 0
    fit = history.exposure(live)
    assert fit.context_fixtures == MIN_FIXTURES
    assert fit.adjusted_share == pytest.approx(0.65)
    assert fit.pooled_share == pytest.approx(0.75)
    target = replace(
        results[0],
        fixture_id=7,
        kickoff=KICKOFF.isoformat(),
        available_at=(KICKOFF + timedelta(hours=2)).isoformat(),
    )
    records = list(paired_fixture(target, [live], results, history))
    report = summarize(records)
    assert report["coverage"] == {"MISSED": 15, "PAIRED": 1}
    assert report["b_minus_a_95"] is None
    pair = next(row for row in records if row["status"] == "PAIRED")
    assert pair["a"]["line"] == pair["b"]["line"] == "1.5"
    assert pair["a"]["observation_id"] == pair["b"]["observation_id"]
    assert report["b"]["brier"] == pytest.approx(
        (1 - pair["b"]["over_probability"]) ** 2
    )
    live["teams"]["home"]["red_cards"] = 1
    assert history.exposure(live).adjusted_share == fit.pooled_share
