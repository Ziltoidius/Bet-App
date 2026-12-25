"""Model B. Estimate remaining scoring exposure from prior regulation results."""

import json
from collections import defaultdict
from dataclasses import dataclass
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from hashlib import sha256

from .goal_baselines import linear_goal_prediction
from .goal_baselines import poisson_probabilities
from .goal_baselines import total_score
from .observation_normalization import SIDES
from .observation_normalization import nonnegative_int
from .observation_replay import regulation_minute

MODEL_VERSION = "GOAL_B_EMPIRICAL_1"
MIN_FIXTURES = 20
MIN_GOALS = 20
CONTEXT_PRIOR = 30


@dataclass(frozen=True)
class ScoringPoint:
    fixture_id: int
    available_at: datetime
    total: int
    remaining: int
    context: tuple | None
    observation_id: str


@dataclass(frozen=True)
class Exposure:
    fixtures: int
    goals: int
    context_fixtures: int
    pooled_share: float | None = None
    adjusted_share: float | None = None
    history_id: str | None = None
    latest_result_at: str | None = None


def score_context(row):
    reds = [nonnegative_int(row["teams"][side].get("red_cards")) for side in SIDES]
    if None in reds:
        return None
    gap = abs(row["score"]["home"] - row["score"]["away"])
    return min(gap, 2), any(reds)


class ScoringHistory:
    def __init__(self):
        self.points = defaultdict(dict)

    def add_fixture(self, result, accepted):
        """Bind the first valid score at each minute before checking the final."""
        if result.provider_status != "FT" or any(
            nonnegative_int(value) is None
            for value in (result.home_goals, result.away_goals)
        ):
            return
        kickoff = datetime.fromisoformat(result.kickoff)
        final_at = datetime.fromisoformat(result.available_at)
        if final_at <= kickoff:
            return
        total = result.home_goals + result.away_goals
        seen = set()
        for row in accepted:
            if row["fixture_key"]["fixture_id"] != result.fixture_id:
                msg = "Scoring history fixture mismatch."
                raise ValueError(msg)
            minute = regulation_minute(row)
            key = row["period"], minute
            current = total_score(row)
            captured = datetime.fromisoformat(row["available_at_utc"])
            if (
                minute is None
                or key in seen
                or current is None
                or "STALE_SCORE" in row["quality_flags"]
                or captured < kickoff
            ):
                continue
            seen.add(key)
            if (
                row["score"]["home"] > result.home_goals
                or row["score"]["away"] > result.away_goals
            ):
                continue
            self.points[key][result.fixture_id] = ScoringPoint(
                result.fixture_id,
                max(captured, final_at),
                total,
                total - current,
                score_context(row),
                row["observation_id"],
            )

    def exposure(self, row):
        cutoff = min(
            datetime.fromisoformat(row["kickoff_utc"]),
            datetime.fromisoformat(row["available_at_utc"]),
        )
        key = row["period"], regulation_minute(row)
        points = [
            point
            for point in self.points.get(key, {}).values()
            if point.fixture_id != row["fixture_key"]["fixture_id"]
            and point.available_at < cutoff
        ]
        context = score_context(row)
        similar = [p for p in points if context is not None and p.context == context]
        goals = sum(p.total for p in points)
        if len(points) < MIN_FIXTURES or goals < MIN_GOALS:
            return Exposure(len(points), goals, len(similar))
        remaining = sum(p.remaining for p in points)
        share = remaining / goals
        adjusted = share
        if len(similar) >= MIN_FIXTURES:
            # Shrink the conditional remaining rate toward the pooled rate.
            pooled_rate = remaining / len(points)
            rate = (sum(p.remaining for p in similar) + CONTEXT_PRIOR * pooled_rate) / (
                len(similar) + CONTEXT_PRIOR
            )
            adjusted = rate / (goals / len(points))
        identity = json.dumps(
            [
                MODEL_VERSION,
                key,
                context,
                sorted(
                    (
                        p.fixture_id,
                        p.observation_id,
                        p.available_at.isoformat(),
                        p.total,
                        p.remaining,
                        p.context,
                    )
                    for p in points
                ),
            ],
            separators=(",", ":"),
        )
        return Exposure(
            len(points),
            goals,
            len(similar),
            share,
            adjusted,
            sha256(identity.encode()).hexdigest(),
            max(p.available_at for p in points).isoformat(),
        )


def empirical_goal_prediction(observation, expectation, line, history):
    """Use the same eligibility, line and Poisson contract as Model A."""
    base = replace(
        linear_goal_prediction(observation, expectation, line),
        model_version=MODEL_VERSION,
    )
    if base.status != "PREDICTED":
        return base, None
    fit = history.exposure(observation)
    if fit.adjusted_share is None:
        return replace(
            base,
            status="INSUFFICIENT_SCORING_HISTORY",
            expected_remaining=None,
            over_probability=None,
            under_probability=None,
        ), fit
    remaining = (expectation.home_goals + expectation.away_goals) * fit.adjusted_share
    needed = int(Decimal(base.line)) - base.current_total + 1
    over, under = poisson_probabilities(needed, remaining)
    evidence = sha256(
        f"{expectation.evidence_id}:{fit.history_id}".encode()
    ).hexdigest()
    available = max(
        datetime.fromisoformat(expectation.available_at),
        datetime.fromisoformat(fit.latest_result_at),
    )
    return replace(
        base,
        evidence_available_at=available.isoformat(),
        expected_remaining=remaining,
        over_probability=over,
        under_probability=under,
        evidence_id=evidence,
    ), fit
