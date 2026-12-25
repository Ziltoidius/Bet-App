"""Offline P2 regulation total-goals probability baseline."""

import math
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from decimal import InvalidOperation

from .observation_normalization import nonnegative_int
from .observation_normalization import positive_id
from .observation_normalization import utc_timestamp
from .observation_replay import regulation_minute

REGULATION_MINUTES = 90
MODEL_VERSION = "GOAL_A_LINEAR_1"
HALF_POINT = Decimal("0.5")


@dataclass(frozen=True)
class PrematchExpectation:
    fixture_id: int
    home_goals: float
    away_goals: float
    evidence_id: str
    available_at: str

    def __post_init__(self):
        if positive_id(self.fixture_id) is None or not self.evidence_id:
            msg = "Prematch expectations require fixture identity and evidence."
            raise ValueError(msg)
        for value in (self.home_goals, self.away_goals):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
                or value < 0
            ):
                msg = "Expected goals must be finite nonnegative numbers."
                raise ValueError(msg)
        if not math.isfinite(self.home_goals + self.away_goals):
            msg = "Combined expected goals must be finite."
            raise ValueError(msg)
        object.__setattr__(self, "available_at", utc_timestamp(self.available_at))


@dataclass(frozen=True)
class GoalPrediction:
    fixture_id: int
    observation_id: str
    available_at: str
    model_version: str
    market_type: str
    period: str
    scope: str
    line: str
    status: str
    current_total: int | None
    expected_remaining: float | None = None
    over_probability: float | None = None
    under_probability: float | None = None
    evidence_id: str | None = None
    evidence_available_at: str | None = None


def half_point_line(value):
    try:
        line = Decimal(str(value))
    except InvalidOperation:
        msg = "Expected a positive half-point goal line."
        raise ValueError(msg) from None
    if not line.is_finite() or line <= 0 or line % 1 != HALF_POINT:
        msg = "Expected a positive half-point goal line."
        raise ValueError(msg)
    return line


def total_score(observation):
    home = nonnegative_int(observation["score"].get("home"))
    away = nonnegative_int(observation["score"].get("away"))
    return home + away if home is not None and away is not None else None


def poisson_probabilities(needed, expected):
    """Return complementary over and under probabilities for a half-point line."""
    if type(needed) is not int or not isinstance(expected, (int, float)):
        msg = "Poisson inputs require an integer target and a numeric expectation."
        raise ValueError(msg)
    if isinstance(expected, bool) or not math.isfinite(expected) or expected < 0:
        msg = "Poisson expectation must be finite and nonnegative."
        raise ValueError(msg)
    if needed <= 0:
        return 1.0, 0.0
    if expected == 0:
        return 0.0, 1.0
    if needed == 1:
        return -math.expm1(-expected), math.exp(-expected)

    # Sum the smaller-side tail around its boundary to avoid cancellation
    # and the overflow of raising the expectation to large powers.
    if needed > expected:
        count = needed
        term = math.exp(count * math.log(expected) - expected - math.lgamma(count + 1))
        over = term
        while term > over * 1e-15:
            count += 1
            term *= expected / count
            over += term
        over = min(1.0, over)
        return over, 1.0 - over

    count = needed - 1
    term = math.exp(count * math.log(expected) - expected - math.lgamma(count + 1))
    under = term
    while count and term > under * 1e-15:
        term *= count / expected
        count -= 1
        under += term
    under = min(1.0, under)
    return 1.0 - under, under


def linear_goal_prediction(observation, expectation, line):
    """Model A uses only known prematch evidence and nominal regulation exposure."""
    line = half_point_line(line)
    fixture_id = observation["fixture_key"]["fixture_id"]
    current_total = total_score(observation)
    base = {
        "fixture_id": fixture_id,
        "observation_id": observation["observation_id"],
        "available_at": observation["available_at_utc"],
        "model_version": MODEL_VERSION,
        "market_type": "total_goals",
        "period": "FT",
        "scope": "match_total",
        "line": str(line),
        "current_total": current_total,
    }
    if expectation is not None and expectation.fixture_id != fixture_id:
        msg = "Prematch evidence belongs to a different fixture."
        raise ValueError(msg)

    minute = regulation_minute(observation)
    if minute is None or minute >= REGULATION_MINUTES:
        return GoalPrediction(**base, status="INELIGIBLE_CLOCK")
    if current_total is None or "STALE_SCORE" in observation["quality_flags"]:
        return GoalPrediction(**base, status="SCORE_UNAVAILABLE")
    needed = int(line) - current_total + 1
    if needed <= 0:
        return GoalPrediction(**base, status="SETTLED_LINE")

    kickoff = observation.get("kickoff_utc")
    if expectation is None or kickoff is None:
        return GoalPrediction(**base, status="PREMATCH_UNAVAILABLE")
    available = datetime.fromisoformat(expectation.available_at)
    if available >= datetime.fromisoformat(
        kickoff
    ) or available > datetime.fromisoformat(observation["available_at_utc"]):
        return GoalPrediction(**base, status="PREMATCH_UNAVAILABLE")

    remaining = (expectation.home_goals + expectation.away_goals) * (
        (REGULATION_MINUTES - minute) / REGULATION_MINUTES
    )
    over, under = poisson_probabilities(needed, remaining)
    return GoalPrediction(
        **base,
        status="PREDICTED",
        expected_remaining=remaining,
        over_probability=over,
        under_probability=under,
        evidence_id=expectation.evidence_id,
        evidence_available_at=expectation.available_at,
    )


def settle_goal_prediction(
    prediction, *, fixture_id, provider_status, final_home, final_away
):
    """Settle an eligible half-point market only from verified regulation FT."""
    if fixture_id != prediction.fixture_id:
        msg = "Settlement fixture differs from prediction fixture."
        raise ValueError(msg)
    if prediction.status != "PREDICTED" or provider_status != "FT":
        return None
    home, away = nonnegative_int(final_home), nonnegative_int(final_away)
    if home is None or away is None:
        return None
    return "OVER" if home + away > Decimal(prediction.line) else "UNDER"
