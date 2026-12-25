import json
from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from bet_app.apps.matches.live_match_monitor import save_sample
from bet_app.apps.matches.parity_replay import check_regime
from bet_app.apps.matches.parity_replay import market_check
from bet_app.apps.matches.parity_replay import review
from bet_app.apps.matches.parity_replay import same_forecast
from bet_app.apps.matches.test_live_corner_monitor import create_fixture_with_history


@pytest.mark.django_db(transaction=True)
def test_archive_is_independent(tmp_path, django_assert_num_queries):
    match = create_fixture_with_history(timezone.now() + timedelta(hours=1))
    stats = [
        {
            "team": {"id": match.home_team.remote_id},
            "statistics": [{"type": "Corner Kicks", "value": 4}],
        }
    ]
    save_sample(
        match,
        {
            "fixture": {"status": {"short": "2H", "elapsed": 65}},
            "teams": {
                "home": {"id": match.home_team.remote_id},
                "away": {"id": match.away_team.remote_id},
            },
        },
        stats,
        [],
    )
    path = tmp_path / "p4.gz"
    out = StringIO()
    call_command("replay_p4", "--freeze", str(path), stdout=out)
    report = json.loads(out.getvalue())
    assert report["checks"]["corner_v1_sides"] == {
        "MATCH": 1,
        "MISSING_COUNTER_OR_BASELINE": 1,
    }
    assert report["checks"]["yellow_v3"] == {"MISSING_COUNTER_OR_KICKOFF": 1}
    match.live_samples.update(forecasts={})
    with django_assert_num_queries(0):
        assert review(path) == report
    with pytest.raises(CommandError):
        call_command("replay_p4", "--freeze", str(path))
    assert review(path) == report


def test_yellow_exclusions():
    assert check_regime(65, (1, 1), [], None) == "INSUFFICIENT_NO_LOOKBACK"
    assert (
        check_regime(65, (1, 0), [(60, (0, 0))], None) == "INELIGIBLE_BURST_BELOW_TWO"
    )
    assert check_regime(65, (1, 1), [(60, (0, 0))], None) == "UNKNOWN_WORKER_SELECTION"
    assert (
        check_regime(65, (0, 0), [(60, (1, 0))], None) == "INSUFFICIENT_NON_MONOTONIC"
    )


def test_quote_evidence():
    row = {"period": "2H", "minute": 70, "market": None}
    assert market_check(row) == "MISSING_SNAPSHOT"
    row["market"] = {"status": "blocked"}
    assert market_check(row) == "QUOTE_BLOCKED"
    row["minute"] = 85
    assert market_check(row) == "INELIGIBLE_MINUTE"


@pytest.mark.django_db(transaction=True)
def test_swapped_team_counters_remain_differences(tmp_path):
    match = create_fixture_with_history(timezone.now() + timedelta(hours=1))
    stats = [
        {
            "team": {"id": team.remote_id},
            "statistics": [{"type": "Corner Kicks", "value": count}],
        }
        for team, count in [(match.home_team, 1), (match.away_team, 2)]
    ]
    save_sample(
        match,
        {
            "fixture": {"status": {"short": "2H", "elapsed": 65}},
            "teams": {
                "home": {"id": match.home_team.remote_id},
                "away": {"id": match.away_team.remote_id},
            },
        },
        stats,
        [],
    )
    stats[0]["statistics"][0]["value"] = 2
    stats[1]["statistics"][0]["value"] = 1
    match.live_samples.update(team_statistics=stats)
    path = tmp_path / "swap.gz"
    call_command("replay_p4", "--freeze", str(path), stdout=StringIO())
    report = review(path)
    assert report["checks"]["corner_v1_sides"] == {"DIFFERENCE": 2}
    assert all(item["matches_opposite_team_counters"] for item in report["differences"])


def test_rounding_cannot_hide_gate_change():
    threshold = 0.65

    def gate(row):
        return row["probability"] >= threshold

    saved = {"probability": threshold}
    assert same_forecast(saved, {"probability": threshold + 1e-16}, gate)
    assert not same_forecast(saved, {"probability": threshold - 1e-16}, gate)
