import json
from dataclasses import asdict
from datetime import datetime
from datetime import time
from datetime import timedelta
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.utils import timezone

from bet_app.apps.core_data.models import Competition
from bet_app.apps.matches.alert_comparison import cohort_path
from bet_app.apps.matches.fixture_refresh import SCHEDULE_TIMEZONE
from bet_app.apps.matches.goal_prematch_history import fit_prematch_expectation
from bet_app.apps.matches.goal_prematch_history import fixture_record
from bet_app.apps.matches.models import Match


class Command(BaseCommand):
    help = "Freeze the remaining scheduled fixtures this week for admin comparison."

    def handle(self, *args, **options):
        now = timezone.now()
        zone = ZoneInfo(SCHEDULE_TIMEZONE)
        today = now.astimezone(zone).date()
        monday = today - timedelta(days=today.weekday())
        stop = datetime.combine(monday + timedelta(days=7), time.min, tzinfo=zone)
        path = cohort_path(monday)
        if path.exists():
            msg = f"Week already frozen at {path}"
            raise CommandError(msg)
        matches = Match.objects.select_related(
            "season__competition", "home_team", "away_team"
        )
        upcoming = list(
            matches.filter(
                season__competition__in=Competition.objects.enabled_for_import(),
                kickoff__gt=now,
                kickoff__lt=stop,
                status=Match.Status.SCHEDULED,
            ).order_by("kickoff", "remote_id")
        )
        if not upcoming:
            msg = "No upcoming monitored fixtures this week."
            raise CommandError(msg)
        history = [
            fixture_record(match)
            for match in matches.filter(
                season_id__in={item.season_id for item in upcoming},
                provider_status="FT",
                kickoff__lt=now,
                updated_at__lte=now,
            )
        ]
        cohort = {}
        for match in upcoming:
            fixture = fixture_record(match)
            fit = fit_prematch_expectation(fixture, history, now.isoformat())
            cohort[match.remote_id] = {
                "fixture": asdict(fixture),
                "fit": asdict(fit) if fit else None,
            }
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", dir=path.parent) as temp:
            json.dump(cohort, temp, indent=2)
            temp.flush()
            path.hardlink_to(temp.name)
        self.stdout.write(f"Frozen {len(cohort)} fixtures in {path}")
