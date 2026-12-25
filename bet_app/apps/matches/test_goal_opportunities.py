from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from http import HTTPStatus
from threading import Barrier
from types import SimpleNamespace

import pytest
from django.core.management.base import CommandError
from django.db import connection
from django.db import connections
from django.urls import reverse
from django.utils import timezone

from bet_app.apps.matches.goal_alerts import record_goal_sample
from bet_app.apps.matches.goal_opportunities import expire_goal_candidates
from bet_app.apps.matches.goal_opportunities import record_goal_decision
from bet_app.apps.matches.goal_opportunities import set_goal_policy
from bet_app.apps.matches.goal_rules import CANDIDATE_SECONDS
from bet_app.apps.matches.management.commands.benchmark_goal_models import G2_SIZE
from bet_app.apps.matches.management.commands.benchmark_goal_models import G2_START
from bet_app.apps.matches.management.commands.benchmark_goal_models import (
    validation_cohort,
)
from bet_app.apps.matches.management.commands.evaluate_opportunities import evaluate
from bet_app.apps.matches.models import GoalAlert
from bet_app.apps.matches.models import GoalDecision
from bet_app.apps.matches.models import GoalOpportunity
from bet_app.apps.matches.models import GoalSample
from bet_app.apps.matches.test_goal_alerts import fixture


def near(minute, shots=2):
    detail = fixture(minute, shots)
    for block in detail["statistics"]:
        block["statistics"][1]["value"] = 1
    return detail


@pytest.fixture
def pilot(db, monkeypatch):
    now = timezone.now()
    monkeypatch.setattr(timezone, "now", lambda: now)
    policy = set_goal_policy(enabled=True)

    def capture(detail):
        nonlocal now
        now += timedelta(seconds=30)
        record_goal_sample(detail, now)
        return GoalDecision.objects.first()

    for minute in (50, 51, 52):
        capture(fixture(minute, 0))
    return policy, capture


def test_candidate_and_admin(pilot, admin_client):
    policy, capture = pilot
    first = capture(near(60))
    assert first.action == "candidate"
    assert capture(near(59)).reason == "LATE_MATCH_CLOCK"
    assert capture(near(60)).action == "hold"
    assert capture(near(61, 3)).action == "armed"
    confirmed = capture(fixture(62, 4))
    assert confirmed.action == "confirmed"
    assert confirmed.opportunity_id == first.opportunity_id
    assert confirmed.opportunity.line == first.opportunity.line
    assert GoalAlert.objects.count() == 1
    assert record_goal_decision(confirmed.sample, confirmed.evaluations) == confirmed
    assert record_goal_decision(first.sample, first.evaluations) is None
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT policy_id, anchor_id, state "
            "FROM matches_goalopportunity WHERE id=%s",
            [first.opportunity_id],
        )
        assert cursor.fetchone() == (policy.pk, first.sample_id, "confirmed")
        cursor.execute(
            "SELECT sample_id, opportunity_id, action "
            "FROM matches_goaldecision WHERE id=%s",
            [confirmed.pk],
        )
        assert cursor.fetchone() == (
            confirmed.sample_id,
            first.opportunity_id,
            "confirmed",
        )
        cursor.execute(
            "SELECT revision,digest FROM matches_goalpolicyrevision WHERE id=%s",
            [policy.pk],
        )
        assert cursor.fetchone() == (policy.revision, policy.digest)
    for name, obj in (
        ("goalpolicyrevision", policy),
        ("goaldecision", confirmed),
        ("goalopportunity", confirmed.opportunity),
    ):
        response = admin_client.get(
            reverse(f"admin:matches_{name}_change", args=[obj.pk])
        )
        assert response.status_code == HTTPStatus.OK
        assert str(obj).encode() in response.content
    set_goal_policy(enabled=False)
    assert GoalOpportunity.objects.get().state == "confirmed"


def test_retirement_and_stale_retry(pilot):
    policy, capture = pilot
    candidate = capture(near(60))
    set_goal_policy(enabled=False)
    assert GoalOpportunity.objects.get().reason == "POLICY_RETIRED"
    assert record_goal_decision(candidate.sample, candidate.evaluations) is None
    new = set_goal_policy(enabled=True)
    assert new.pk != policy.pk
    assert capture(fixture(61, 3)).policy_id == new.pk


def test_candidate_expires_without_poll(pilot):
    _, capture = pilot
    decision = capture(near(60))
    assert (
        expire_goal_candidates(
            decision.sample.captured_at + timedelta(seconds=CANDIDATE_SECONDS)
        )
        == 1
    )
    assert GoalOpportunity.objects.get().state == "expired"
    assert capture(near(61, 3)).reason == "EPISODE_CLOSED"


def test_changed_score_blocks_confirmation(pilot):
    _, capture = pilot
    capture(near(60))
    changed = fixture(61, 3)
    changed["goals"]["away"] = 1
    assert capture(changed).reason == "SCORE_CHANGED"
    assert GoalOpportunity.objects.get().state == "invalidated"


@pytest.mark.django_db(transaction=True)
def test_concurrent_retry_creates_one_decision():
    set_goal_policy(enabled=True)
    sample = GoalSample.objects.create(
        fixture_id=701,
        captured_at=timezone.now(),
        minute=60,
        matchup="East vs West",
        competition="Test",
        observation={"score": {"home": 1, "away": 0}},
    )
    barrier = Barrier(2)

    def record():
        try:
            barrier.wait(timeout=5)
            return record_goal_decision(
                sample, {"GOAL_OVER_01 v1.0": {"status": "MATCHED"}}
            ).pk
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: record(), range(2)))
    assert results[0] == results[1]
    assert GoalDecision.objects.count() == GoalOpportunity.objects.count() == 1


def test_validation_uses_first_monitored_fixtures_after_cutoff():
    matches = [
        SimpleNamespace(
            pk=i, remote_id=i + 100, kickoff=G2_START + timedelta(minutes=i)
        )
        for i in range(-1, G2_SIZE + 2)
    ]
    with pytest.raises(CommandError, match="incomplete"):
        validation_cohort(matches, set(range(-1, G2_SIZE - 1)))
    cohort = validation_cohort(matches, set(range(-1, G2_SIZE + 2)) - {1})
    assert len(cohort) == G2_SIZE
    assert cohort == [100, *range(102, G2_SIZE + 101)]


def test_agreeing_rules_share_one_opportunity(pilot):
    _, capture = pilot
    capture(fixture(55, 0))
    decision = capture(fixture(65, 4))
    assert decision.action == "confirmed"
    assert set(decision.opportunity.contributors) == {
        "GOAL_OVER_01 v1.0",
        "GOAL_OVER_03 v1.1",
    }
    assert set(GoalAlert.objects.values_list("strategy", flat=True)) == set(
        decision.opportunity.contributors
    )
    assert GoalOpportunity.objects.count() == 1
    assert capture(fixture(65, 4)).reason == "ALREADY_CONFIRMED"


def test_opportunity_report(pilot):
    _, capture = pilot
    capture(near(60))
    assert evaluate()["rows"][0]["market_outcome"] == "unavailable"
    capture(fixture(61, 4))
    report = evaluate()
    assert report["paired_markets"] == 1
    assert report["rows"][0]["lead_seconds"] == timedelta(seconds=30).total_seconds()
    assert report["rows"][0]["market_outcome"] == "pending"
