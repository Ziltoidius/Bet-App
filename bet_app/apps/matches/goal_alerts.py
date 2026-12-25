"""Local goal research. This module has no delivery path."""

import logging
import os
from datetime import timedelta
from decimal import Decimal
from itertools import batched

from django.core.management.base import CommandError
from django.db import transaction
from django.utils import timezone

from bet_app.apps.core_data.api_football import fetch

from .goal_baselines import total_score
from .goal_opportunities import expire_goal_candidates
from .goal_opportunities import record_goal_decision
from .goal_rules import evaluate_rules
from .live_match_monitor import FIXTURE_BATCH_SIZE
from .models import GoalAlert
from .models import GoalSample
from .observation_normalization import SIDES
from .observation_normalization import normalize_fixture_detail
from .observation_replay import regulation_minute
from .observation_replay import replay_observations

logger = logging.getLogger(__name__)
FIFTEEN_MINUTES = 15
SETTLEMENT_LIMIT = timedelta(hours=6)


def goal_signals(row):
    yield from matched_signals(evaluate_rules(row))


def matched_signals(evaluations):
    for strategy, evaluation in evaluations.items():
        if evaluation["status"] == "MATCHED":
            yield strategy, evaluation["evidence"]


@transaction.atomic
def record_goal_sample(detail, captured_at):
    fixture_id = detail["fixture"]["id"]
    observation = {
        "kind": "observation",
        **normalize_fixture_detail(
            detail,
            source={
                "run_id": f"goal-{fixture_id}",
                "capture_id": captured_at.isoformat(),
            },
            timing={"finished_at": captured_at.isoformat()},
        ),
    }
    minute = regulation_minute(observation)
    if minute is None:
        return 0
    teams = detail["teams"]
    history = GoalSample.objects.filter(fixture_id=fixture_id)
    latest = history.first()
    if latest:
        previous = latest.observation
        if captured_at <= latest.captured_at or any(
            previous["teams"][side]["team_id"] != observation["teams"][side]["team_id"]
            for side in SIDES
        ):
            return 0
    sample = GoalSample.objects.create(
        fixture_id=fixture_id,
        captured_at=captured_at,
        minute=minute,
        competition=detail["league"]["name"],
        matchup=f"{teams['home']['name']} vs {teams['away']['name']}",
        observation=observation,
    )
    recent = history.filter(minute__gte=minute - FIFTEEN_MINUTES).values_list(
        "observation", flat=True
    )
    row = list(replay_observations(recent))[-1]
    created = 0
    evaluations = evaluate_rules(row)
    for strategy, evidence in matched_signals(evaluations):
        _, added = GoalAlert.objects.get_or_create(
            fixture_id=fixture_id,
            strategy=strategy,
            defaults={
                "sample": sample,
                "line": Decimal(total_score(observation)) + Decimal("0.5"),
                "evidence": evidence,
            },
        )
        created += added
    record_goal_decision(sample, evaluations)
    return created


def settle_fixture(detail, now):
    fixture = detail["fixture"]
    score = (detail.get("score") or {}).get("fulltime") or {}
    total = total_score({"score": score})
    pending = GoalAlert.objects.filter(
        fixture_id=fixture["id"], outcome=GoalAlert.Outcome.PENDING
    )
    for alert in pending.select_related("sample"):
        start = alert.sample.observation
        outcome = GoalAlert.Outcome.UNGRADED
        final = ""
        if (
            fixture["status"]["short"] in {"FT", "AET", "PEN"}
            and total is not None
            and all(
                detail["teams"][side]["id"] == start["teams"][side]["team_id"]
                and score[side] >= start["score"][side]
                for side in SIDES
            )
        ):
            final = f"{score['home']}-{score['away']}"
            outcome = (
                GoalAlert.Outcome.HIT if total > alert.line else GoalAlert.Outcome.MISS
            )
        if total is not None or fixture["status"]["short"] in {"ABD", "CANC", "AWD"}:
            pending.filter(pk=alert.pk).update(
                outcome=outcome, final_score=final, settled_at=now
            )


def collect_goal_alerts(*, capture=True):
    key = os.environ.get("API_FOOTBALL_KEY", "").strip()
    if not key:
        msg = "Set API_FOOTBALL_KEY for local goal monitoring."
        raise CommandError(msg)
    now = timezone.now()
    expire_goal_candidates(now)
    pending = GoalAlert.objects.filter(outcome=GoalAlert.Outcome.PENDING)
    pending.filter(sample__captured_at__lt=now - SETTLEMENT_LIMIT).update(
        outcome=GoalAlert.Outcome.UNGRADED, settled_at=now
    )
    live = fetch(key, "fixtures", live="all") if capture else []
    ids = {
        row["fixture"]["id"]
        for row in live
        if row["fixture"]["status"]["short"] in {"1H", "2H"}
    }
    ids.update(pending.values_list("fixture_id", flat=True))
    result = {"fixtures": len(ids), "alerts": 0, "errors": 0}
    for batch in batched(sorted(ids), FIXTURE_BATCH_SIZE, strict=False):
        try:
            filters = (
                {"id": batch[0]}
                if len(batch) == 1
                else {"ids": "-".join(map(str, batch))}
            )
            details = fetch(key, "fixtures", **filters)
        except CommandError:
            logger.exception("Goal fixture batch failed for %s", batch)
            result["errors"] += 1
            continue
        captured_at = timezone.now()
        for detail in details:
            try:
                status = detail["fixture"]["status"]["short"]
                if status in {"FT", "AET", "PEN", "ABD", "CANC", "AWD"}:
                    settle_fixture(detail, captured_at)
                elif capture and status in {"1H", "2H"}:
                    result["alerts"] += record_goal_sample(detail, captured_at)
            except (KeyError, ValueError, TypeError, AttributeError, OverflowError):
                logger.exception("Invalid goal fixture in batch %s", batch)
                result["errors"] += 1
    return result
