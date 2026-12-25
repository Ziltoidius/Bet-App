"""Walk-forward paired goal predictions and fixture-clustered scoring."""

import math
from collections import Counter
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from datetime import timedelta
from decimal import Decimal
from random import Random
from statistics import mean

from .goal_baselines import linear_goal_prediction
from .goal_baselines import settle_goal_prediction
from .goal_baselines import total_score
from .goal_benchmark import slots_from_trace
from .goal_empirical import empirical_goal_prediction
from .goal_prematch_history import fit_prematch_expectation
from .observation_replay import replay_observations

BOOTSTRAPS = 2000
SEED = 20261223
BINS = 10


def paired_fixture(fixture, observations, results, scoring_history):
    cutoff = datetime.fromisoformat(fixture.kickoff) - timedelta(microseconds=1)
    prematch = fit_prematch_expectation(fixture, results, cutoff.isoformat())
    expectation = prematch.expectation if prematch else None
    trace = list(replay_observations(observations))
    for slot, row in slots_from_trace(trace, [fixture.fixture_id]):
        record = {
            "slot": asdict(slot),
            "kickoff": fixture.kickoff,
            "competition_id": fixture.competition_id,
            "season": fixture.season,
            "a": None,
            "b": None,
            "exposure": None,
            "outcome": None,
            "final_status": fixture.provider_status,
            "result_updated_at": fixture.available_at,
            "status": "MISSED",
        }
        if row is None:
            yield record
            continue
        record["score"] = row["score"]
        record["red_cards"] = {
            side: team["red_cards"] for side, team in row["teams"].items()
        }
        line = Decimal(total_score(row)) + Decimal("0.5")
        a = linear_goal_prediction(row, expectation, line)
        b, exposure = empirical_goal_prediction(row, expectation, line, scoring_history)
        outcome = settle_goal_prediction(
            a,
            fixture_id=fixture.fixture_id,
            provider_status=fixture.provider_status,
            final_home=fixture.home_goals,
            final_away=fixture.away_goals,
        )
        if outcome and (
            datetime.fromisoformat(fixture.available_at)
            <= datetime.fromisoformat(slot.available_at)
            or fixture.home_goals < row["score"]["home"]
            or fixture.away_goals < row["score"]["away"]
        ):
            outcome = None
        if outcome:
            record["final_score"] = [fixture.home_goals, fixture.away_goals]
        status = b.status
        if status == "PREDICTED":
            status = "PAIRED" if outcome else "OUTCOME_UNAVAILABLE"
        yield {
            **record,
            "a": asdict(a),
            "b": asdict(b),
            "outcome": outcome,
            "exposure": asdict(exposure) if exposure else None,
            "status": status,
        }
    accepted = (item["observation"] for item in trace if item["status"] == "ACCEPTED")
    scoring_history.add_fixture(fixture, accepted)


def losses(probability, actual):
    likelihood = probability if actual else 1 - probability
    return (probability - actual) ** 2, -math.log(max(1e-15, likelihood))


def model_metrics(pairs, model):
    bins = defaultdict(list)
    scores = []
    for pair in pairs:
        probability = pair[model]["over_probability"]
        actual = int(pair["outcome"] == "OVER")
        bins[min(int(probability * BINS), BINS - 1)].append((probability, actual))
        scores.append(losses(probability, actual))
    calibration = []
    for index, items in sorted(bins.items()):
        probabilities, outcomes = zip(*items, strict=True)
        calibration.append(
            {
                "lower": index / BINS,
                "n": len(items),
                "predicted": mean(probabilities),
                "observed": mean(outcomes),
            }
        )
    brier, log_loss = zip(*scores, strict=True)
    return {
        "brier": mean(brier),
        "log_loss": mean(log_loss),
        "calibration": calibration,
        "ece": sum(abs(b["predicted"] - b["observed"]) * b["n"] for b in calibration)
        / len(pairs),
    }


def paired_intervals(pairs):
    clusters = defaultdict(list)
    for pair in pairs:
        actual = pair["outcome"] == "OVER"
        a, b = [losses(pair[key]["over_probability"], actual) for key in ("a", "b")]
        clusters[pair["slot"]["fixture_id"]].append((b[0] - a[0], b[1] - a[1]))
    if len(clusters) <= 1:
        return None
    totals = [
        (len(rows), sum(x for x, _ in rows), sum(y for _, y in rows))
        for rows in clusters.values()
    ]
    rng = Random(SEED)  # noqa: S311 - reproducible fixture resampling
    samples = {"brier": [], "log_loss": []}
    for _ in range(BOOTSTRAPS):
        draws = rng.choices(totals, k=len(totals))
        count = sum(row[0] for row in draws)
        for i, metric in enumerate(samples, start=1):
            samples[metric].append(sum(row[i] for row in draws) / count)
    return {
        metric: [sorted(values)[int(q * BOOTSTRAPS)] for q in (0.025, 0.975)]
        for metric, values in samples.items()
    }


def summarize(records):
    pairs = [row for row in records if row["status"] == "PAIRED"]
    summary = {
        "fixtures": len({row["slot"]["fixture_id"] for row in records}),
        "slots": len(records),
        "coverage": dict(Counter(row["status"] for row in records)),
        "a_predictions": sum(
            row["a"] is not None and row["a"]["status"] == "PREDICTED"
            for row in records
        ),
        "b_predictions": sum(
            row["b"] is not None and row["b"]["status"] == "PREDICTED"
            for row in records
        ),
        "paired_fixtures": len({row["slot"]["fixture_id"] for row in pairs}),
    }
    if pairs:
        summary.update(
            a=model_metrics(pairs, "a"),
            b=model_metrics(pairs, "b"),
            b_minus_a_95=paired_intervals(pairs),
            over_rate=mean(row["outcome"] == "OVER" for row in pairs),
        )
    return summary
