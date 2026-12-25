from datetime import UTC
from datetime import datetime
from datetime import timedelta
from http import HTTPStatus

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse
from django.utils import timezone

from bet_app.apps.matches.models import CornerAlert
from bet_app.apps.matches.models import LiveMatchSample
from bet_app.apps.matches.models import Match
from bet_app.apps.matches.test_live_corner_monitor import create_fixture_with_history


@pytest.mark.django_db
def test_weekly_replay(admin_client, settings, tmp_path, monkeypatch):
    settings.BASE_DIR = tmp_path
    now = datetime(2026, 12, 23, 15, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: now)
    match = create_fixture_with_history(now + timedelta(days=3))
    for index in range(5):
        Match.objects.create(
            remote_id=200 + index,
            season=match.season,
            home_team=match.home_team,
            away_team=match.away_team,
            kickoff=now - timedelta(days=7 + index),
            provider_status="FT",
            status=Match.Status.FINISHED,
            home_goals=2,
            away_goals=0,
        )
    call_command("freeze_alert_week")
    with pytest.raises(CommandError, match="already frozen"):
        call_command("freeze_alert_week")
    trigger_minute = 66
    endpoint = 76
    for minute, shots in [(56, 0), (60, 1), (62, 2), (66, 4), (76, 5)]:
        now = match.kickoff + timedelta(minutes=minute + 15)
        sample = LiveMatchSample.objects.create(
            match=match,
            fixture={
                "fixture": {
                    "id": match.remote_id,
                    "status": {"short": "2H", "elapsed": minute},
                },
                "goals": {"home": 0, "away": 1},
            },
            team_statistics=[
                {
                    "team": {"id": 10},
                    "statistics": [
                        {"type": "Total Shots", "value": shots},
                        {"type": "Blocked Shots", "value": shots},
                        {"type": "Corner Kicks", "value": int(minute == endpoint)},
                    ],
                },
                {
                    "team": {"id": 20},
                    "statistics": [
                        {"type": "Fouls", "value": shots},
                        {"type": "Yellow Cards", "value": 0},
                    ],
                },
            ],
        )
        if minute == trigger_minute:
            trigger = sample
    CornerAlert.objects.create(
        match=match, sample=trigger, side="home", threshold=5, probability=0.8
    )
    url = reverse("admin:matches_livematchsample_comparison")
    page = admin_client.get(url)
    assert page.status_code == HTTPStatus.OK
    assert b"Corners v1" in page.content
    assert [
        (item["strategy"], item["outcome"]) for item in page.context_data["rows"]
    ] == [
        ("CORNER_EQUALIZER v1", "Hit"),
        ("YELLOW_DEFENDING v1", "Miss"),
    ]
    sample.delete()
    trigger.team_statistics.pop()
    trigger.save()
    page = admin_client.get(url)
    assert [item["outcome"] for item in page.context_data["rows"]] == ["Ungraded"]
    assert b"Missing or corrected fouls" in page.content


@pytest.mark.django_db
def test_comparison_requires_legacy_permissions(user, client):
    user.is_staff = True
    user.save()
    client.force_login(user)
    response = client.get(reverse("admin:matches_livematchsample_comparison"))
    assert response.status_code == HTTPStatus.FORBIDDEN
