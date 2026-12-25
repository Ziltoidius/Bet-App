import json
from collections import Counter

from django.core.management.base import BaseCommand

from bet_app.apps.matches.corner_forecast import qualifies_for_alert
from bet_app.apps.matches.models import CornerAlert
from bet_app.apps.matches.models import LiveMatchSample
from bet_app.apps.matches.models import YellowCardAlert
from bet_app.apps.matches.yellow_card_regimes import v3_threshold
from bet_app.apps.matches.yellow_cards import ALERT_PROBABILITY
from bet_app.apps.matches.yellow_cards import alert_target


def replay(saved, counts, uncertain, fixtures):
    expected = {}
    for sample in saved:
        match = sample.match_id
        row = fixtures.setdefault(match, Counter())
        row["samples"] += 1
        row["corner_v1_samples"] += bool(sample.forecasts)
        for side, forecast in sample.forecasts.items():
            counts["corner_v1"] += 1
            try:
                if qualifies_for_alert(forecast):
                    key = ("corner_v1", match, side, forecast["threshold"])
                    expected.setdefault(key, (sample.pk, forecast["probability"]))
            except (KeyError, TypeError):
                uncertain.add(("corner_v1", match, side))
        snapshot = getattr(sample, "corner_market_snapshot", None)
        if snapshot and snapshot.candidate:
            row["corner_v3_candidates"] += 1
            counts["corner_v3_candidates"] += 1
            candidate = snapshot.candidate
            side = candidate["scope"]
            target = candidate["current_corners"] + candidate["required_corners"]
            expected.setdefault(
                ("corner_v3", match, side, target),
                (sample.pk, candidate["probability"]),
            )
        cards = getattr(sample, "yellow_card_forecast", None)
        if cards:
            row["yellow_forecasts"] += 1
            counts["yellow_" + cards.version] += 1
            minimum = ALERT_PROBABILITY
            if cards.version == "v3":
                if sample.elapsed_minute is None:
                    uncertain.add(("yellow", match, "match"))
                    continue
                minimum = v3_threshold(sample.elapsed_minute)
            target = alert_target(cards.probabilities, minimum=minimum)
            if target is not None:
                expected.setdefault(("yellow", match, "match", 0), (sample.pk, target))
    return expected


def coverage(fixtures, expected, actual):
    replayed = Counter(key[1] for key in expected)
    recorded = Counter(key[1] for key in actual)
    rows = []
    totals = Counter()
    for match, counts in sorted(fixtures.items()):
        corners = counts["corner_v1_samples"] + counts["corner_v3_candidates"]
        cards = counts["yellow_forecasts"]
        totals["fixtures"] += 1
        totals["samples"] += counts["samples"]
        totals["common_fixtures"] += bool(corners and cards)
        totals["without_corner_inputs"] += not corners
        totals["without_yellow_inputs"] += not cards
        totals["without_alert_keys"] += not (replayed[match] or recorded[match])
        rows.append(
            {
                "match_id": match,
                "samples": counts["samples"],
                "corner_v1_samples": counts["corner_v1_samples"],
                "corner_v3_candidates": counts["corner_v3_candidates"],
                "yellow_forecasts": cards,
                "replayed_keys": replayed[match],
                "recorded_keys": recorded[match],
            }
        )
    return {"totals": totals, "fixtures": rows}


def parity():
    counts = Counter()
    uncertain = set()
    samples = (
        LiveMatchSample.objects.select_related(
            "corner_market_snapshot", "yellow_card_forecast"
        )
        .only(
            "match_id",
            "elapsed_minute",
            "forecasts",
            "corner_market_snapshot__candidate",
            "yellow_card_forecast__version",
            "yellow_card_forecast__probabilities",
        )
        .order_by("match_id", "captured_at", "pk")
    )
    fixtures = {}
    expected = replay(samples.iterator(), counts, uncertain, fixtures)
    actual = {
        ("corner_" + alert.version, alert.match_id, alert.side, alert.threshold): (
            alert.sample_id,
            alert.probability,
        )
        for alert in CornerAlert.objects.all()
    }
    for alert in YellowCardAlert.objects.select_related("forecast"):
        actual["yellow", alert.match_id, "match", 0] = (
            alert.forecast.sample_id,
            alert.target,
        )
    results = Counter()
    differences = []
    for key in sorted(expected.keys() | actual.keys()):
        prediction = expected.get(key)
        recorded = actual.get(key)
        status = "MATCH"
        if key[:3] in uncertain or prediction is None:
            status = "INSUFFICIENT_DATA"
        elif prediction != recorded:
            # The market publish flag was never stored with the quote.
            status = "INSUFFICIENT_DATA" if key[0] == "corner_v3" else "REGRESSION"
        results[f"{key[0]}/{status}"] += 1
        if status != "MATCH":
            differences.append(
                {
                    "key": key,
                    "replayed": prediction,
                    "recorded": recorded,
                    "status": status,
                }
            )
    return {
        "coverage": coverage(fixtures, expected, actual),
        "inputs": counts,
        "results": results,
        "incomplete_scopes": sorted(uncertain),
        "differences": differences,
    }


class Command(BaseCommand):
    help = "Replay stored forecast gates and compare first alerts without sending."

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(parity(), sort_keys=True))
