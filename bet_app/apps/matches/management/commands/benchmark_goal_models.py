"""Export paired P2 predictions from archived local live samples."""

import json
from dataclasses import replace
from datetime import UTC
from datetime import date
from datetime import datetime
from datetime import time
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from bet_app.apps.matches.demo_dashboard import saved_observation
from bet_app.apps.matches.goal_comparison import paired_fixture
from bet_app.apps.matches.goal_comparison import summarize
from bet_app.apps.matches.goal_empirical import ScoringHistory
from bet_app.apps.matches.goal_prematch_history import fixture_record
from bet_app.apps.matches.models import LiveMatchSample
from bet_app.apps.matches.models import Match

G2_START = datetime(2026, 12, 23, 12, 45, tzinfo=UTC)
G2_SIZE = 400


def validation_cohort(matches, monitored):
    eligible = [
        m.remote_id for m in matches if m.pk in monitored and m.kickoff >= G2_START
    ]
    if len(eligible) < G2_SIZE:
        msg = f"G2 validation cohort incomplete: {len(eligible)} of {G2_SIZE} fixtures."
        raise CommandError(msg)
    return eligible[:G2_SIZE]


def observations(match, before, invalid):
    samples = (
        match.live_samples.filter(captured_at__lt=before)
        .values(
            "pk",
            "captured_at",
            "fixture__fixture",
            "fixture__teams",
            "fixture__goals",
            "team_statistics",
        )
        .order_by("captured_at", "pk")
    )
    for sample in samples.iterator():
        detail = {
            name: sample[f"fixture__{name}"] for name in ("fixture", "teams", "goals")
        }
        try:
            yield saved_observation(
                LiveMatchSample(
                    pk=sample["pk"],
                    captured_at=sample["captured_at"],
                    match=match,
                    fixture=detail,
                    team_statistics=sample["team_statistics"],
                )
            )
        except (TypeError, KeyError, AttributeError, OverflowError, ValueError):
            invalid.append(sample["pk"])


class Command(BaseCommand):
    help = __doc__

    def add_arguments(self, parser):
        parser.add_argument(
            "--g2-validation",
            action="store_true",
            help="Score the frozen 400-fixture cohort only.",
        )
        parser.add_argument(
            "--before",
            type=date.fromisoformat,
            required=True,
            help="Exclusive UTC archive cutoff",
        )
        parser.add_argument(
            "--output", type=Path, required=True, help="New JSON Lines file"
        )

    def handle(self, *args, before, output, **options):
        cutoff = datetime.combine(before, time.min, tzinfo=UTC)
        matches = (
            Match.objects.filter(kickoff__lt=cutoff)
            .select_related("season__competition", "home_team", "away_team")
            .order_by("kickoff", "remote_id")
        )
        results = [
            fixture_record(match) for match in matches if match.updated_at < cutoff
        ]
        monitored = set(
            LiveMatchSample.objects.filter(captured_at__lt=cutoff).values_list(
                "match_id", flat=True
            )
        )
        cohort = (
            validation_cohort(matches, monitored) if options["g2_validation"] else None
        )
        history = ScoringHistory()
        records = []
        invalid = []
        for match in matches:
            if match.pk not in monitored:
                continue
            fixture = fixture_record(match)
            if match.updated_at >= cutoff:
                fixture = replace(
                    fixture,
                    provider_status="UNAVAILABLE",
                    home_goals=None,
                    away_goals=None,
                )
            rows = observations(match, cutoff, invalid)
            predictions = list(paired_fixture(fixture, rows, results, history))
            if cohort is None or match.remote_id in cohort:
                records.extend(predictions)
            if cohort and match.remote_id == cohort[-1]:
                break
        report = {
            "before": before.isoformat(),
            "invalid_samples": invalid,
            **summarize(records),
        }
        if cohort:
            report["validation_fixture_ids"] = cohort
            report["challenger_improves_all"] = bool(report["paired_fixtures"]) and all(
                report["b"][metric] < report["a"][metric]
                for metric in ("brier", "log_loss", "ece")
            )
        output.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", dir=output.parent) as temp:
            for record in records:
                temp.write(json.dumps(record, sort_keys=True, allow_nan=False) + "\n")
            temp.flush()
            output.hardlink_to(temp.name)
        self.stdout.write(json.dumps(report, indent=2, allow_nan=False))
