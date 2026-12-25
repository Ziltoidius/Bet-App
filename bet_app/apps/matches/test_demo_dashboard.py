from datetime import UTC
from datetime import datetime
from http import HTTPStatus
from unittest.mock import Mock

import pytest
from django.core.management.base import CommandError
from django.urls import reverse

from bet_app.apps.matches.models import LiveMatchSample
from bet_app.apps.matches.tasks import enqueue_market_corner_alert
from bet_app.apps.matches.tasks import push_telegram_corner_alerts
from bet_app.apps.matches.tasks import push_telegram_market_corner_alert
from bet_app.apps.matches.tasks import push_telegram_yellow_card_alerts
from bet_app.apps.matches.telegram_alerts import send_message
from bet_app.apps.matches.test_live_corner_monitor import create_fixture_with_history


@pytest.mark.django_db
def test_demo_replays_without_delivery(admin_client):
    url = reverse("admin:matches_livematchsample_demo")
    page = admin_client.get(url)
    assert page.status_code == HTTPStatus.OK
    decisions_per_status = 4
    assert page.content.count(b"<strong>MATCHED</strong>") == decisions_per_status
    assert page.content.count(b"<strong>REJECTED</strong>") == decisions_per_status
    match = create_fixture_with_history(datetime(2026, 12, 10, 18, tzinfo=UTC))
    LiveMatchSample.objects.create(
        match=match,
        fixture={
            "fixture": {
                "id": match.remote_id,
                "status": {"short": "2H", "elapsed": 56},
            },
            "goals": {"home": 0, "away": 1},
        },
    )
    listing = admin_client.get(reverse("admin:matches_livematchsample_changelist"))
    assert url.encode() in listing.content
    params = {"fixture": match.remote_id}
    assert b"FAVORITE_EVIDENCE_UNAVAILABLE" in admin_client.get(url, params).content
    page = admin_client.get(url, {**params, "favorite": "home"})
    assert b"FAVORITE_TRAILING" in page.content
    assert b"DEMO_CORNERS v1" in page.content
    assert b"DEMO_GOALS v1" in page.content
    assert (
        b"FAVORITE_NOT_TRAILING"
        in admin_client.get(url, {**params, "favorite": "away"}).content
    )
    assert b"No saved samples" in admin_client.get(url, {"fixture": 999}).content


@pytest.mark.django_db
def test_demo_requires_sample_permission(client, user):
    user.is_staff = True
    user.save()
    client.force_login(user)
    page = client.get(reverse("admin:matches_livematchsample_demo"))
    assert page.status_code == HTTPStatus.FORBIDDEN


def test_disabled_telegram_blocks_queued_and_direct_sends(settings, monkeypatch):
    settings.TELEGRAM_ALERTS_ENABLED = False
    enqueue = Mock()
    monkeypatch.setattr(push_telegram_market_corner_alert, "apply_async", enqueue)
    now = datetime.now(UTC)
    enqueue_market_corner_alert(1, now)
    enqueue.assert_not_called()
    assert push_telegram_market_corner_alert.run(1)["status"] == "disabled"
    for task in (push_telegram_corner_alerts, push_telegram_yellow_card_alerts):
        assert task.run(now.isoformat())["status"] == "disabled"
    with pytest.raises(CommandError, match="disabled"):
        send_message("test", 1, "demo", photo_url="test")
    with pytest.raises(CommandError, match="disabled"):
        send_message("test", 1, "demo")
