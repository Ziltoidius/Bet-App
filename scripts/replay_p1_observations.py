"""Read normalized JSON Lines from stdin and emit a deterministic replay trace."""

import json
import sys

from bet_app.apps.matches.observation_replay import replay_observations


def main():
    rows = (json.loads(line) for line in sys.stdin if line.strip())
    for result in replay_observations(rows):
        sys.stdout.write(json.dumps(result, sort_keys=True, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
