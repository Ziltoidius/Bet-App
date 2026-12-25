"""PostgreSQL simulation only. No transport, worker registration or live tables."""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from statistics import quantiles
from time import perf_counter
from uuid import uuid4

import pytest
from django.db import connection
from django.db import connections
from django.db import transaction
from django.utils import timezone

from bet_app.apps.matches.goal_alerts import record_goal_sample
from bet_app.apps.matches.goal_opportunities import set_goal_policy
from bet_app.apps.matches.models import GoalDecision
from bet_app.apps.matches.models import GoalOpportunity
from bet_app.apps.matches.models import GoalPolicyRevision
from bet_app.apps.matches.test_goal_alerts import fixture

LEASE = timedelta(seconds=10)
RETRY = timedelta(seconds=3)
TTL = timedelta(seconds=60)
MIN_REMAINING = timedelta(seconds=5)
pytestmark = pytest.mark.django_db(transaction=True)


@pytest.fixture
def simulated_queue():
    if connection.vendor != "postgresql":
        pytest.skip("Requires PostgreSQL row locks")
    with connection.cursor() as cursor:
        cursor.execute("""
            CREATE TABLE g3_test_queue (
                episode bigint PRIMARY KEY REFERENCES matches_goalopportunity(id),
                state text DEFAULT 'pending', token uuid, lease timestamptz,
                attempts integer DEFAULT 0, due timestamptz, expires timestamptz
            )
        """)
    try:
        yield set_goal_policy(enabled=True)
    finally:
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE g3_test_queue")


def enqueue(episode, now):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO g3_test_queue (episode, due, expires)
            SELECT o.id, %s, %s FROM matches_goalopportunity o
            JOIN matches_goalpolicyrevision p ON p.id=o.policy_id
            WHERE o.id=%s AND o.state='confirmed' AND p.retired_at IS NULL
            ON CONFLICT DO NOTHING
        """,
            [now, now + TTL, episode],
        )


@transaction.atomic
def claim(now):
    token = uuid4()
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE g3_test_queue SET state='uncertain'
            WHERE state='sending' AND lease <= %s
        """,
            [now],
        )
        cursor.execute(
            """
            UPDATE g3_test_queue q SET state='suppressed'
            FROM matches_goalopportunity o JOIN matches_goalpolicyrevision p
            ON p.id=o.policy_id WHERE q.episode=o.id
            AND q.state IN ('pending','claimed')
            AND (p.retired_at IS NOT NULL OR q.expires < %s)
        """,
            [now + MIN_REMAINING],
        )
        cursor.execute(
            """
            UPDATE g3_test_queue SET state='claimed', token=%s, lease=%s
            WHERE episode=(
                SELECT episode FROM g3_test_queue
                WHERE (state='pending' AND due <= %s)
                OR (state='claimed' AND lease <= %s)
                ORDER BY due, episode LIMIT 1 FOR UPDATE SKIP LOCKED
            ) RETURNING episode
        """,
            [token, now + LEASE, now, now],
        )
        return token if cursor.fetchone() else None


@transaction.atomic
def begin_send(token, now):
    policy = (
        GoalPolicyRevision.objects.select_for_update().filter(retired_at=None).first()
    )
    if not policy:
        return False
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE g3_test_queue q SET state='sending', attempts=attempts+1
            FROM matches_goalopportunity o WHERE q.episode=o.id AND o.policy_id=%s
            AND token=%s AND q.state='claimed' AND lease >= %s AND expires >= %s
        """,
            [policy.pk, token, now + MIN_REMAINING, now + MIN_REMAINING],
        )
        return cursor.rowcount == 1


def finish(token, now, *, accepted):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            UPDATE g3_test_queue SET state=CASE WHEN %s THEN 'sent'
                WHEN attempts >= 2 OR expires < %s THEN 'suppressed'
                ELSE 'pending' END, due=%s
            WHERE state='sending' AND token=%s AND lease > %s
        """,
            [accepted, now + RETRY + MIN_REMAINING, now + RETRY, token, now],
        )
        return cursor.rowcount == 1


@pytest.fixture
def queued(simulated_queue):
    now = timezone.now()
    record_goal_sample(fixture(55, 0), now)
    with transaction.atomic(durable=True):
        record_goal_sample(fixture(65, 4), timezone.now())
        episode = GoalOpportunity.objects.get().pk
        enqueue(episode, now)
        enqueue(episode, now)
    return now


def status():
    with connection.cursor() as cursor:
        cursor.execute("SELECT state, attempts FROM g3_test_queue")
        return cursor.fetchall()


def test_concurrent_claim_and_retry(queued):
    def worker(_):
        try:
            return claim(queued)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        (first,) = filter(None, pool.map(worker, range(2)))
    assert begin_send(first, queued)
    assert finish(first, queued, accepted=False)
    assert claim(queued) is None
    now = queued + RETRY
    second = claim(now)
    assert begin_send(second, now)
    assert not finish(first, now, accepted=True)
    assert finish(second, now, accepted=True)
    assert claim(now + LEASE) is None
    assert status() == [("sent", 2)]


def test_crashes_before_and_after_send(queued):
    old = claim(queued)
    now = queued + LEASE
    new = claim(now)
    assert not begin_send(old, now)
    assert begin_send(new, now)
    assert claim(now + LEASE) is None
    assert not finish(new, now + LEASE, accepted=True)
    assert status() == [("uncertain", 1)]


@pytest.mark.parametrize("claimed", [True, False])
def test_retired_revision_cannot_dispatch(queued, claimed):
    token = claim(queued) if claimed else None
    set_goal_policy(enabled=False)
    set_goal_policy(enabled=True)
    if token:
        assert not begin_send(token, queued)
    assert claim(queued) is None
    assert status() == [("suppressed", 0)]


def test_expired_retry(queued):
    token = claim(queued)
    assert begin_send(token, queued)
    assert finish(token, queued, accepted=False)
    assert claim(queued + TTL) is None
    assert status() == [("suppressed", 1)]


@pytest.mark.skipif(os.getenv("G3_BENCHMARK") != "1", reason="Opt-in durable load test")
def test_durable_peak(simulated_queue):
    with connection.cursor() as cursor:
        for setting in ("SHOW fsync", "SHOW synchronous_commit"):
            cursor.execute(setting)
            assert cursor.fetchone() == ("on",)
    fixture_count = 40
    rounds = 16
    confirmation_minute = 65
    workers = 4

    def capture_batch(batch, minute):
        times = []
        try:
            for fixture_id in batch:
                detail = fixture(minute, 0 if minute < confirmation_minute else 4)
                detail["fixture"]["id"] = fixture_id
                started = perf_counter()
                with transaction.atomic(durable=True):
                    now = timezone.now()
                    if record_goal_sample(detail, now):
                        episode = GoalOpportunity.objects.get(fixture_id=fixture_id).pk
                        enqueue(episode, now)
                times.append((perf_counter() - started) * 1000)
            return times
        finally:
            connections.close_all()

    timings = []
    bursts = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for minute in range(50, 50 + rounds):
            started = perf_counter()
            jobs = [
                pool.submit(
                    capture_batch, range(i + 1, fixture_count + 1, workers), minute
                )
                for i in range(workers)
            ]
            for job in jobs:
                timings.extend(job.result())
            bursts.append((perf_counter() - started) * 1000)
    assert GoalDecision.objects.count() == len(timings) == fixture_count * rounds
    assert status() == [("pending", 0)] * fixture_count
    percentiles = quantiles(timings, n=100, method="inclusive")
    print(  # noqa: T201
        "G3 milliseconds",
        {
            "samples": len(timings),
            "workers": workers,
            "p50": percentiles[49],
            "p95": percentiles[94],
            "p99": percentiles[98],
            "max_burst": max(bursts),
            "confirmation_burst": bursts[-1],
        },
    )


def test_retry_limit(queued):
    for now in (queued, queued + RETRY):
        token = claim(now)
        assert begin_send(token, now)
        assert finish(token, now, accepted=False)
    assert claim(queued + LEASE) is None
    assert status() == [("suppressed", 2)]


def test_signal_and_enqueue_rollback(simulated_queue):
    record_goal_sample(fixture(55, 0), timezone.now())
    with transaction.atomic(durable=True):
        record_goal_sample(fixture(65, 4), timezone.now())
        enqueue(GoalOpportunity.objects.get().pk, timezone.now())
        assert status() == [("pending", 0)]
        transaction.set_rollback(True)
    assert not GoalOpportunity.objects.exists()
    assert status() == []
