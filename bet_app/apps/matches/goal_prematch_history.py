"""Versioned historical input for the initial offline goal comparator."""

import json
from dataclasses import asdict
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from statistics import mean

from .goal_baselines import PrematchExpectation
from .observation_normalization import nonnegative_int
from .observation_normalization import utc_timestamp

HISTORY_LIMIT = 10
MIN_LEAGUE_RESULTS = 5
PRIOR_MATCHES = 5
FIT_VERSION = "goal-history-home-away-10-shrink5-v1"


@dataclass(frozen=True)
class HistoricalResult:
    fixture_id: int
    competition_id: int
    season: int
    home_team_id: int
    away_team_id: int
    kickoff: str
    available_at: str
    provider_status: str
    home_goals: int | None
    away_goals: int | None


@dataclass(frozen=True)
class PrematchFit:
    expectation: PrematchExpectation
    history_fixture_ids: tuple[int, ...]
    home_history_count: int
    away_history_count: int
    fit_version: str = FIT_VERSION


def eligible_results(fixture, history, cutoff):
    seen = {}
    for row in history:
        if (
            row.fixture_id == fixture.fixture_id
            or row.competition_id != fixture.competition_id
            or row.season != fixture.season
            or row.provider_status != "FT"
            or nonnegative_int(row.home_goals) is None
            or nonnegative_int(row.away_goals) is None
        ):
            continue
        kickoff = datetime.fromisoformat(utc_timestamp(row.kickoff))
        available = datetime.fromisoformat(utc_timestamp(row.available_at))
        if kickoff >= cutoff or available > cutoff or available < kickoff:
            continue
        if row.fixture_id in seen and seen[row.fixture_id] != row:
            msg = "Conflicting historical results for one fixture."
            raise ValueError(msg)
        seen[row.fixture_id] = row
    return sorted(
        seen.values(),
        key=lambda row: (datetime.fromisoformat(row.kickoff), row.fixture_id),
        reverse=True,
    )


def shrink(values, league_mean):
    return (sum(values) + PRIOR_MATCHES * league_mean) / (len(values) + PRIOR_MATCHES)


def fit_prematch_expectation(fixture, history, as_of):
    """Estimate attacking and opposing defensive rates from frozen prior results."""
    as_of = utc_timestamp(as_of)
    cutoff = datetime.fromisoformat(as_of)
    if cutoff >= datetime.fromisoformat(utc_timestamp(fixture.kickoff)):
        msg = "Prematch fitting cutoff must precede kickoff."
        raise ValueError(msg)

    eligible = eligible_results(fixture, history, cutoff)
    if len(eligible) < MIN_LEAGUE_RESULTS:
        return None
    home_mean = mean(row.home_goals for row in eligible)
    away_mean = mean(row.away_goals for row in eligible)
    home_history = [
        row for row in eligible if row.home_team_id == fixture.home_team_id
    ][:HISTORY_LIMIT]
    away_history = [
        row for row in eligible if row.away_team_id == fixture.away_team_id
    ][:HISTORY_LIMIT]

    expected_home = mean(
        (
            shrink([row.home_goals for row in home_history], home_mean),
            shrink([row.home_goals for row in away_history], home_mean),
        )
    )
    expected_away = mean(
        (
            shrink([row.away_goals for row in away_history], away_mean),
            shrink([row.away_goals for row in home_history], away_mean),
        )
    )
    evidence = json.dumps(
        {
            "method": FIT_VERSION,
            "fixture": fixture.fixture_id,
            "cutoff": as_of,
            "history": [asdict(row) for row in eligible],
        },
        sort_keys=True,
    )
    return PrematchFit(
        expectation=PrematchExpectation(
            fixture.fixture_id,
            expected_home,
            expected_away,
            sha256(evidence.encode()).hexdigest(),
            as_of,
        ),
        history_fixture_ids=tuple(row.fixture_id for row in eligible),
        home_history_count=len(home_history),
        away_history_count=len(away_history),
    )


def fixture_record(match):
    return HistoricalResult(
        match.remote_id,
        match.season.competition.remote_id,
        match.season.year,
        match.home_team.remote_id,
        match.away_team.remote_id,
        match.kickoff.isoformat(),
        match.updated_at.isoformat(),
        match.provider_status,
        match.home_goals,
        match.away_goals,
    )
