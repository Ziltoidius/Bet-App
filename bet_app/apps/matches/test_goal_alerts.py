from datetime import UTC
from datetime import datetime
from datetime import timedelta
from decimal import Decimal
from http import HTTPStatus

import pytest
from django.db import connection
from django.urls import reverse
from django.utils import timezone

from bet_app.apps.matches import goal_alerts
from bet_app.apps.matches.models import GoalAlert
from bet_app.apps.matches.models import GoalSample
from bet_app.apps.matches.tasks import monitor_local_goals


def fixture(minute, shots):
    return {
        "fixture": {"id": 701, "status": {"short": "2H", "elapsed": minute}},
        "teams": {"home": {"id": 1, "name": "East"}, "away": {"id": 2, "name": "West"}},
        "league": {"name": "Test league"},
        "goals": {"home": 1, "away": 0},
        "statistics": [
            {
                "team": {"id": team},
                "statistics": [
                    {"type": "Total Shots", "value": shots},
                    {"type": "Shots on Goal", "value": shots},
                    {"type": "Shots insidebox", "value": shots},
                    {"type": "Red Cards", "value": 0},
                ],
            }
            for team in (1, 2)
        ],
    }


@pytest.mark.django_db
def test_local_goals_and_admin(admin_client, settings, monkeypatch):
    now = datetime(2026, 12, 23, 20, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: now)
    monkeypatch.setenv("API_FOOTBALL_KEY", "test")
    monkeypatch.setattr(goal_alerts, "fetch", lambda *args, **kwargs: [detail])
    settings.LOCAL_GOAL_MONITOR = False
    assert monitor_local_goals.run() == {"status": "disabled"}
    settings.LOCAL_GOAL_MONITOR = True
    for minute, shots in [(50, 0), (55, 1), (65, 3), (65, 3)]:
        detail = fixture(minute, shots)
        now += timedelta(minutes=1)
        assert monitor_local_goals.run()["errors"] == 0
    expected_rules = {"GOAL_OVER_01 v1.0", "GOAL_OVER_03 v1.1"}
    assert set(GoalAlert.objects.values_list("strategy", flat=True)) == expected_rules
    alert = GoalAlert.objects.first()
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT fixture_id, sample_id, line FROM matches_goalalert WHERE id=%s",
            [alert.pk],
        )
        assert cursor.fetchone() == (701, alert.sample_id, Decimal("1.5"))
    for instance, name in [(alert, "goalalert"), (alert.sample, "goalsample")]:
        url = reverse(f"admin:matches_{name}_change", args=[instance.pk])
        page = admin_client.get(url)
        assert page.status_code == HTTPStatus.OK
        assert b"East vs West" in page.content
        assert b"701" in page.content
    detail["fixture"]["status"]["short"] = "FT"
    detail["score"] = {"fulltime": {"home": 1, "away": 1}}
    monitor_local_goals.run(capture_until=now.isoformat())
    assert not GoalAlert.objects.exclude(outcome="hit").exists()
    page = admin_client.get(
        reverse("admin:matches_goalalert_changelist"), {"review": "today"}
    )
    assert b"100.0% hit rate" in page.content
    assert b"Over 1.5" in page.content
    assert b"1-1" in page.content


@pytest.mark.django_db
@pytest.mark.parametrize(("final", "result"), [(1, "miss"), (0, "ungraded")])
def test_goal_score_correction_and_missing_data(final, result):
    now = timezone.now()
    goal_alerts.record_goal_sample(fixture(55, 1), now)
    detail = fixture(65, 3)
    detail["statistics"][0]["statistics"].pop()
    assert goal_alerts.record_goal_sample(detail, now + timedelta(minutes=10)) == 0
    detail = fixture(65, 3)
    assert goal_alerts.record_goal_sample(detail, now + timedelta(minutes=11)) == 1
    detail["fixture"]["status"]["short"] = "FT"
    detail["score"] = {"fulltime": {"home": final, "away": 0}}
    goal_alerts.settle_fixture(detail, now + timedelta(minutes=45))
    assert GoalAlert.objects.get().outcome == result
    assert GoalSample.objects.exists()


@pytest.mark.django_db
def test_local_capture_without_deadline(settings, monkeypatch):
    settings.LOCAL_GOAL_MONITOR = True
    monkeypatch.setenv("API_FOOTBALL_KEY", "test")
    now = datetime(2027, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: now)
    monkeypatch.setattr(goal_alerts, "fetch", lambda *args, **kwargs: [fixture(60, 2)])
    assert monitor_local_goals.run()["fixtures"] == 1
    assert GoalSample.objects.get().captured_at == now
