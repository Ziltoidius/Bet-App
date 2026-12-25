"""Transactional, shadow-only opportunities for unpriced goal observations."""

from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .goal_baselines import total_score
from .goal_rules import CANDIDATE_SECONDS
from .goal_rules import DEFINITION
from .goal_rules import DIGEST
from .models import GoalDecision
from .models import GoalOpportunity
from .models import GoalPolicyRevision

State = GoalOpportunity.State
OPEN = (State.CANDIDATE, State.ARMED)


@transaction.atomic
def set_goal_policy(*, enabled):
    current = (
        GoalPolicyRevision.objects.select_for_update().filter(retired_at=None).first()
    )
    now = timezone.now()
    if current and enabled and current.digest == DIGEST:
        return current
    if current:
        current.retired_at = now
        current.save(update_fields=["retired_at"])
        current.goalopportunity_set.filter(state__in=OPEN).update(
            state=State.INVALIDATED, reason="POLICY_RETIRED", updated_at=now
        )
    if enabled:
        latest = GoalPolicyRevision.objects.order_by("-revision").first()
        return GoalPolicyRevision.objects.create(
            revision=latest.revision + 1 if latest else 1,
            definition=DEFINITION,
            digest=DIGEST,
            effective_at=now,
        )
    return None


def expire_goal_candidates(now):
    return GoalOpportunity.objects.filter(state__in=OPEN, expires_at__lte=now).update(
        state=State.EXPIRED, reason="TTL_EXPIRED", updated_at=now
    )


def transition(opportunity, state, reason, now):
    opportunity.state = state
    opportunity.reason = reason
    opportunity.updated_at = now
    opportunity.save(update_fields=["state", "reason", "updated_at", "contributors"])
    return opportunity, state.value, reason


def invalidation_reason(anchor, sample):
    if anchor.observation["period"] != sample.observation["period"]:
        return "PERIOD_CHANGED"
    if anchor.observation["score"] != sample.observation["score"]:
        return "SCORE_CHANGED"
    return None


def advance_candidate(candidate, sample, previous, evaluations, now):
    anchor = candidate.anchor
    if now >= candidate.expires_at:
        return transition(candidate, State.EXPIRED, "TTL_EXPIRED", now)
    reason = invalidation_reason(anchor, sample)
    if reason:
        return transition(candidate, State.INVALIDATED, reason, now)
    matched = [key for key, item in evaluations.items() if item["status"] == "MATCHED"]
    near = [key for key, item in evaluations.items() if item["status"] == "NEAR"]
    if not set(candidate.contributors).intersection(matched + near):
        return transition(candidate, State.INVALIDATED, "EVIDENCE_LOST", now)
    if (
        sample.minute <= previous.minute
        or sample.observation["teams"] == previous.observation["teams"]
    ):
        return candidate, "hold", "NO_FRESH_ADVANCE"
    if set(candidate.contributors).intersection(matched):
        candidate.contributors = matched
        return transition(candidate, State.CONFIRMED, "RULE_CONFIRMED", now)
    return transition(candidate, State.ARMED, "APPROACHING_THRESHOLD", now)


def decide(policy, sample, previous, evaluations, now):
    opportunities = GoalOpportunity.objects.filter(
        policy=policy, fixture_id=sample.fixture_id
    )
    candidate = (
        opportunities.select_for_update()
        .select_related("anchor")
        .filter(state__in=OPEN)
        .first()
    )
    if candidate:
        return advance_candidate(candidate, sample, previous.sample, evaluations, now)
    matched = [key for key, item in evaluations.items() if item["status"] == "MATCHED"]
    near = [key for key, item in evaluations.items() if item["status"] == "NEAR"]
    if not matched and not near:
        return None, "skip", "NO_QUALIFYING_RULE"
    line = Decimal(total_score(sample.observation)) + Decimal("0.5")
    if opportunities.filter(line=line, state=State.CONFIRMED).exists():
        return None, "suppress", "ALREADY_CONFIRMED"
    expires = sample.captured_at + timedelta(seconds=CANDIDATE_SECONDS)
    if now >= expires:
        return None, "suppress", "STALE_OBSERVATION"
    if (
        not matched
        and opportunities.filter(
            line=line, anchor__observation__period=sample.observation["period"]
        ).exists()
    ):
        return None, "suppress", "EPISODE_CLOSED"
    state = State.CONFIRMED if matched else State.CANDIDATE
    reason = "REACTIVE_MATCH" if matched else "NEAR_THRESHOLD"
    opportunity = GoalOpportunity.objects.create(
        policy=policy,
        fixture_id=sample.fixture_id,
        anchor=sample,
        line=line,
        expires_at=expires,
        state=state,
        reason=reason,
        updated_at=now,
        contributors=matched or near,
    )
    return opportunity, state.value, reason


@transaction.atomic
def record_goal_decision(sample, evaluations):
    # The same registry lock serializes commit with retirement across workers.
    policy = (
        GoalPolicyRevision.objects.select_for_update()
        .filter(digest=DIGEST, retired_at=None, effective_at__lte=sample.captured_at)
        .first()
    )
    if policy is None:
        return None
    decisions = (
        GoalDecision.objects.filter(policy=policy, sample__fixture_id=sample.fixture_id)
        .select_related("sample")
        .order_by("-sample__captured_at")
    )
    previous = decisions.first()
    if previous and previous.sample.captured_at >= sample.captured_at:
        return previous if previous.sample_id == sample.pk else None
    now = timezone.now()
    if any(item.get("reason") == "LATE_MATCH_CLOCK" for item in evaluations.values()):
        opportunity, action, reason = None, "skip", "LATE_MATCH_CLOCK"
    else:
        if previous and previous.reason == "LATE_MATCH_CLOCK":
            previous = decisions.exclude(reason="LATE_MATCH_CLOCK").first()
        opportunity, action, reason = decide(policy, sample, previous, evaluations, now)
    return GoalDecision.objects.create(
        policy=policy,
        sample=sample,
        opportunity=opportunity,
        action=action,
        reason=reason,
        evaluations=evaluations,
        decided_at=now,
    )
