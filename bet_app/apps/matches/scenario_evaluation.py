"""Pure shared P1 tactical scenario and synthetic strategy evaluation."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from hashlib import sha256
from types import MappingProxyType

from .observation_normalization import SIDES
from .observation_normalization import nonnegative_int
from .observation_normalization import positive_id
from .observation_normalization import utc_timestamp
from .observation_replay import HALVES

DEFINITION_ID = "TRAILING_FAVORITE"
DEFINITION_REVISION = 1
PARAMETER_HASH = sha256(b"{}").hexdigest()


class FavoriteStatus(StrEnum):
    UNKNOWN = "UNKNOWN"
    NONE = "NONE"
    TEAM = "TEAM"


class ScenarioStatus(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class FavoriteEvidence:
    fixture_id: int
    status: FavoriteStatus
    team_id: int | None = None
    evidence_id: str | None = None
    source: str | None = None
    revision: str | None = None
    available_at: str | None = None

    def __post_init__(self):
        object.__setattr__(self, "status", FavoriteStatus(self.status))
        if positive_id(self.fixture_id) is None:
            msg = "Favorite evidence requires a positive fixture ID."
            raise ValueError(msg)
        if self.status == FavoriteStatus.TEAM:
            if positive_id(self.team_id) is None:
                msg = "TEAM favorite classification requires a positive team ID."
                raise ValueError(msg)
        elif self.team_id is not None:
            msg = "Only TEAM classification may specify a favorite team."
            raise ValueError(msg)
        if self.status != FavoriteStatus.UNKNOWN and not all(
            (self.evidence_id, self.source, self.revision, self.available_at)
        ):
            msg = "Known favorite classification requires frozen provenance."
            raise ValueError(msg)
        if self.available_at:
            object.__setattr__(self, "available_at", utc_timestamp(self.available_at))


def freeze(value):
    if isinstance(value, (dict, MappingProxyType)):
        return MappingProxyType({key: freeze(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class AsOfContext:
    observation: MappingProxyType
    windows: tuple
    favorite: FavoriteEvidence

    def __post_init__(self):
        object.__setattr__(self, "observation", freeze(self.observation))
        object.__setattr__(self, "windows", freeze(self.windows))

    @classmethod
    def from_replay(cls, row, favorite):
        if row["status"] != "ACCEPTED":
            msg = "Only accepted observations can form evaluation contexts."
            raise ValueError(msg)
        return cls(row["observation"], row["windows"], favorite)


@dataclass(frozen=True)
class ScenarioEvaluation:
    fixture_id: int
    observation_id: str
    subject_id: int
    as_of: str
    period: str
    definition_id: str
    revision: int
    parameter_hash: str
    favorite_evidence_id: str | None
    favorite_revision: str | None
    status: ScenarioStatus
    reason: str


@dataclass(frozen=True)
class StrategyEvaluation:
    strategy_id: str
    revision: int
    scenario: ScenarioEvaluation
    status: str
    reason: str


def favorite_is_known(context):
    favorite = context.favorite
    kickoff = context.observation["kickoff_utc"]
    if favorite.status == FavoriteStatus.UNKNOWN or kickoff is None:
        return False
    available = datetime.fromisoformat(favorite.available_at)
    return available < datetime.fromisoformat(
        kickoff
    ) and available <= datetime.fromisoformat(context.observation["available_at_utc"])


def trailing_status(context, subject_id, side):
    observation = context.observation
    favorite = context.favorite
    if observation["period"] not in HALVES:
        return ScenarioStatus.UNKNOWN, "INELIGIBLE_PERIOD"
    if not favorite_is_known(context):
        return ScenarioStatus.UNKNOWN, "FAVORITE_EVIDENCE_UNAVAILABLE"
    if favorite.status == FavoriteStatus.NONE or favorite.team_id != subject_id:
        return ScenarioStatus.FALSE, "SUBJECT_NOT_FAVORITE"
    if "STALE_SCORE" in observation["quality_flags"]:
        return ScenarioStatus.UNKNOWN, "STALE_SCORE"
    score = observation["score"]
    other_side = "away" if side == "home" else "home"
    subject_goals = nonnegative_int(score.get(side))
    opponent_goals = nonnegative_int(score.get(other_side))
    if subject_goals is None or opponent_goals is None:
        return ScenarioStatus.UNKNOWN, "SCORE_UNAVAILABLE"
    return (
        (ScenarioStatus.TRUE, "FAVORITE_TRAILING")
        if subject_goals < opponent_goals
        else (ScenarioStatus.FALSE, "FAVORITE_NOT_TRAILING")
    )


def evaluate_trailing_favorite(context, subject_id):
    observation = context.observation
    fixture_id = observation["fixture_key"]["fixture_id"]
    favorite = context.favorite
    teams = {team["team_id"]: side for side, team in observation["teams"].items()}
    if (
        favorite.fixture_id != fixture_id
        or len(teams) != len(SIDES)
        or None in teams
        or positive_id(subject_id) is None
        or subject_id not in teams
        or (favorite.status == FavoriteStatus.TEAM and favorite.team_id not in teams)
    ):
        msg = "Favorite evidence and subject must agree with fixture team identities."
        raise ValueError(msg)
    status, reason = trailing_status(context, subject_id, teams[subject_id])
    return ScenarioEvaluation(
        fixture_id=fixture_id,
        observation_id=observation["observation_id"],
        subject_id=subject_id,
        as_of=observation["available_at_utc"],
        period=observation["period"],
        definition_id=DEFINITION_ID,
        revision=DEFINITION_REVISION,
        parameter_hash=PARAMETER_HASH,
        favorite_evidence_id=favorite.evidence_id,
        favorite_revision=favorite.revision,
        status=status,
        reason=reason,
    )


def synthetic_consumers(scenario):
    statuses = {
        ScenarioStatus.TRUE: "MATCHED",
        ScenarioStatus.FALSE: "REJECTED",
        ScenarioStatus.UNKNOWN: "SKIPPED",
    }
    return tuple(
        StrategyEvaluation(
            strategy_id, 1, scenario, statuses[scenario.status], scenario.reason
        )
        for strategy_id in ("DEMO_GOALS", "DEMO_CORNERS")
    )
