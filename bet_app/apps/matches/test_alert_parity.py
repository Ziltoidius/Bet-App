import pytest
from django.utils import timezone

from bet_app.apps.matches.management.commands.check_alert_parity import parity
from bet_app.apps.matches.models import CornerAlert
from bet_app.apps.matches.models import LiveMatchSample
from bet_app.apps.matches.test_live_corner_monitor import create_fixture_with_history
from bet_app.apps.matches.yellow_cards import save_yellow_card_forecast


@pytest.mark.django_db
def test_first_alert_parity():
    match = create_fixture_with_history(timezone.now())
    forecast = {
        "threshold": 5,
        "corners": 3,
        "probability": 0.8,
        "recent_results": [{"corners": 4}, {"corners": 6}],
    }
    samples = [
        LiveMatchSample.objects.create(
            match=match, fixture={}, elapsed_minute=minute, forecasts={"home": forecast}
        )
        for minute in (65, 66)
    ]
    for sample in samples:
        save_yellow_card_forecast(
            sample,
            {
                "version": "v3",
                "current_cards": 2,
                "quiet_minute": 53,
                "quiet_cards": 0,
                "burst_start_minute": 55,
                "burst_cards": 2,
                "league_expected_total": 4,
                "expected_remaining": 2,
                "probabilities": {"3": 0.9, "4": 0.8},
            },
        )
    assert parity()["results"] == {"yellow/MATCH": 1, "corner_v1/REGRESSION": 1}
    CornerAlert.objects.create(
        match=match, sample=samples[0], side="home", threshold=5, probability=0.8
    )
    report = parity()
    assert report["results"] == {"yellow/MATCH": 1, "corner_v1/MATCH": 1}
    assert parity() == report
    assert report["coverage"]["totals"]["common_fixtures"] == 1
    assert report["coverage"]["totals"]["without_alert_keys"] == 0


@pytest.mark.django_db
def test_coverage_includes_samples_without_forecasts():
    match = create_fixture_with_history(timezone.now())
    LiveMatchSample.objects.create(match=match, fixture={})
    report = parity()
    assert report["results"] == {}
    assert report["coverage"]["totals"] == {
        "fixtures": 1,
        "samples": 1,
        "common_fixtures": 0,
        "without_corner_inputs": 1,
        "without_yellow_inputs": 1,
        "without_alert_keys": 1,
    }
    assert report["coverage"]["fixtures"][0]["match_id"] == match.pk
    assert parity() == report
