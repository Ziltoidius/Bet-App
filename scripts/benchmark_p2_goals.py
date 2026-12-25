"""Read normalized JSON Lines and emit offline goal baseline benchmark rows."""

import argparse
import json
import sys
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from bet_app.apps.matches.goal_baselines import PrematchExpectation
from bet_app.apps.matches.goal_baselines import linear_goal_prediction
from bet_app.apps.matches.goal_baselines import total_score
from bet_app.apps.matches.goal_benchmark import benchmark_slots


def expectations_from_file(path):
    expectations = {}
    if path is None:
        return expectations
    for item in json.loads(path.read_text()):
        expectation = PrematchExpectation(**item)
        if expectation.fixture_id in expectations:
            msg = "Duplicate fixture expectation."
            raise ValueError(msg)
        expectations[expectation.fixture_id] = expectation
    return expectations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expectations", type=Path)
    parser.add_argument("--fixture-id", action="append", type=int, default=[])
    args = parser.parse_args()
    expectations = expectations_from_file(args.expectations)
    rows = (json.loads(line) for line in sys.stdin if line.strip())
    for slot, observation in benchmark_slots(rows, args.fixture_id):
        prediction = None
        if observation is not None:
            line = Decimal(total_score(observation)) + Decimal("0.5")
            prediction = asdict(
                linear_goal_prediction(
                    observation, expectations.get(slot.fixture_id), line
                )
            )
        sys.stdout.write(
            json.dumps(
                {"slot": asdict(slot), "prediction": prediction},
                sort_keys=True,
                allow_nan=False,
            )
            + "\n"
        )


if __name__ == "__main__":
    main()
