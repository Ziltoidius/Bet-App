"""Bind first eligible P2 benchmark observations without hindsight."""

from dataclasses import dataclass

from .goal_baselines import total_score
from .observation_replay import regulation_minute
from .observation_replay import replay_observations

BENCHMARK_MINUTES = tuple(range(10, 90, 5))
# With integer minute precision, a displayed offset of two minutes
# cannot establish a strict 120-second bound.
MAX_WHOLE_MINUTE_OFFSET = 1


@dataclass(frozen=True)
class BenchmarkSlot:
    fixture_id: int
    period: str
    target_minute: int
    status: str
    observation_id: str | None = None
    available_at: str | None = None
    observed_minute: int | None = None
    offset_minutes: int | None = None
    clock_precision: str | None = None
    quality_flags: tuple = ()


def benchmark_period(minute):
    return "FIRST_HALF" if minute <= 45 else "SECOND_HALF"  # noqa: PLR2004


def benchmark_slots(rows, fixture_ids=()):
    """Materialize every monitored slot, including fixtures with only gaps."""
    yield from slots_from_trace(replay_observations(rows), fixture_ids)


def slots_from_trace(trace, fixture_ids=()):
    ids = set(fixture_ids)
    selected = {}
    for item in trace:
        row = item["observation"]
        if row["kind"] == "gap":
            ids.add(row["fixture_id"])
            continue
        fixture_id = row["fixture_key"]["fixture_id"]
        ids.add(fixture_id)
        minute = regulation_minute(row)
        if (
            item["status"] != "ACCEPTED"
            or minute is None
            or total_score(row) is None
            or "STALE_SCORE" in row["quality_flags"]
        ):
            continue

        for target in BENCHMARK_MINUTES:
            if (
                row["period"] == benchmark_period(target)
                and 0 <= minute - target <= MAX_WHOLE_MINUTE_OFFSET
            ):
                selected.setdefault((fixture_id, target), row)

    for fixture_id in sorted(ids):
        for target in BENCHMARK_MINUTES:
            period = benchmark_period(target)
            row = selected.get((fixture_id, target))
            if row is None:
                yield BenchmarkSlot(fixture_id, period, target, "MISSED"), None
                continue
            minute = regulation_minute(row)
            yield (
                BenchmarkSlot(
                    fixture_id,
                    period,
                    target,
                    "BOUND",
                    row["observation_id"],
                    row["available_at_utc"],
                    minute,
                    minute - target,
                    row["clock_precision"],
                    tuple(row["quality_flags"]),
                ),
                row,
            )
