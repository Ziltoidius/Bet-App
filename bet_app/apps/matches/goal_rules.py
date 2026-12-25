"""Typed, deterministic rule evaluations for the local full-time goal pilot."""

import json
from dataclasses import asdict
from dataclasses import dataclass
from hashlib import sha256

from .goal_baselines import REGULATION_MINUTES
from .goal_baselines import total_score
from .observation_normalization import SIDES
from .observation_replay import WINDOW_MINUTES
from .observation_replay import regulation_minute


@dataclass(frozen=True)
class GoalRule:
    strategy: str
    window: int
    first: int
    last: int
    shots: int
    on_target: int
    box: int | None = None
    max_reds: int | None = None
    max_gap: int | None = None
    both_teams: bool = False

    def __post_init__(self):
        if (
            self.window not in WINDOW_MINUTES
            or not 0 < self.first <= self.last < REGULATION_MINUTES
            or min(self.shots, self.on_target) <= 0
        ):
            msg = "Invalid goal rule timing or shot requirements."
            raise ValueError(msg)


# Unknown provider xG freshness requires the three-on-target fallback.
RULES = (
    GoalRule("GOAL_OVER_01 v1.0", 10, 35, 82, 4, 3, box=2, max_reds=1),
    GoalRule("GOAL_OVER_03 v1.1", 15, 25, 80, 6, 3, max_gap=1, both_teams=True),
)
POLICY_REVISION = 1
CANDIDATE_SECONDS = 180
DEFINITION = {
    "version": POLICY_REVISION,
    "mode": "shadow",
    "market": "FT_MATCH_TOTAL_GOALS_OVER",
    "line_offset": "0.5",
    "rules": [asdict(rule) for rule in RULES],
    "candidate_seconds": CANDIDATE_SECONDS,
    "near_target_shortfall": 1,
    "notification_owner": False,
}
DIGEST = sha256(json.dumps(DEFINITION, sort_keys=True).encode()).hexdigest()


def combined(values):
    return sum(values) if None not in values else None


def classify(rule, evidence, gap):
    home, away = evidence["home_shots"], evidence["away_shots"]
    if (
        None in (home, away, evidence["on_target"])
        or (rule.box is not None and evidence["inside_box"] is None)
        or (rule.max_reds is not None and evidence["reds"] is None)
    ):
        return "SKIPPED", "MISSING_OR_CORRECTED_COUNTER"
    if (
        home + away < rule.shots
        or (rule.both_teams and min(home, away) == 0)
        or (rule.max_gap is not None and gap > rule.max_gap)
        or (rule.max_reds is not None and evidence["reds"] > rule.max_reds)
        or (rule.box is not None and evidence["inside_box"] < rule.box)
    ):
        return "REJECTED", "RULE_CONDITIONS"
    shortfall = rule.on_target - evidence["on_target"]
    if shortfall <= 0:
        return "MATCHED", "QUALIFIED"
    if shortfall == DEFINITION["near_target_shortfall"]:
        return "NEAR", "ONE_SHOT_ON_TARGET_SHORT"
    return "REJECTED", "LOW_ON_TARGET"


def evaluate_rule(row, rule):
    observation = row["observation"]
    minute = regulation_minute(observation)
    if row["status"] != "ACCEPTED":
        return {"status": "SKIPPED", "reason": row["status"]}
    if minute is None or not rule.first <= minute <= rule.last:
        return {"status": "SKIPPED", "reason": "OUTSIDE_WINDOW"}
    if (
        total_score(observation) is None
        or "STALE_SCORE" in observation["quality_flags"]
    ):
        return {"status": "SKIPPED", "reason": "SCORE_UNAVAILABLE"}
    window = next(
        item for item in row["windows"] if item["target_minutes"] == rule.window
    )
    if window["status"] != "ANCHORED":
        return {"status": "SKIPPED", "reason": window["status"]}
    teams = window["teams"]
    evidence = {
        "anchor": window["anchor_observation_id"],
        "minutes": rule.window,
        "home_shots": teams["home"]["total_shots"]["delta"],
        "away_shots": teams["away"]["total_shots"]["delta"],
        "on_target": combined(
            [teams[side]["shots_on_target"]["delta"] for side in SIDES]
        ),
        "inside_box": combined(
            [teams[side]["shots_inside_box"]["delta"] for side in SIDES]
        ),
        "reds": combined([observation["teams"][side]["red_cards"] for side in SIDES]),
    }
    score = observation["score"]
    status, reason = classify(rule, evidence, abs(score["home"] - score["away"]))
    return {"status": status, "reason": reason, "evidence": evidence}


def evaluate_rules(row):
    return {rule.strategy: evaluate_rule(row, rule) for rule in RULES}
