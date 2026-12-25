"""Read-only snapshot of legacy evidence for offline P4 comparisons."""

import gzip
import json
from datetime import datetime
from decimal import Decimal
from hashlib import file_digest
from itertools import chain
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.db import connection
from django.db import transaction
from django.utils import timezone

from .models import CornerAlert
from .models import LiveMatchSample
from .models import MatchAnalysisSnapshot
from .models import YellowCardAlert

VERSION = "p4-1"


def encode(value):
    if isinstance(value, datetime):
        return value.isoformat(timespec="microseconds")
    if isinstance(value, Decimal):
        return str(value)
    raise TypeError(type(value))


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def rule_sources():
    return {
        name: digest(Path(__file__).with_name(name))
        for name in (
            "corner_forecast.py",
            "corner_markets.py",
            "yellow_card_regimes.py",
            "yellow_cards.py",
            "live_match_monitor.py",
        )
    }


def observations(cutoff):
    samples = (
        LiveMatchSample.objects.filter(captured_at__lt=cutoff)
        .select_related(
            "match__home_team",
            "match__away_team",
            "corner_market_snapshot",
            "yellow_card_forecast",
        )
        .defer(
            "player_statistics",
            "shadow_forecasts",
            "corner_market_snapshot__offset_forecasts",
        )
    )
    for sample in samples.order_by("match_id", "captured_at", "pk").iterator(
        chunk_size=250
    ):
        match = sample.match
        snapshot = getattr(sample, "corner_market_snapshot", None)
        cards = getattr(sample, "yellow_card_forecast", None)
        yield {
            "id": sample.pk,
            "match": match.pk,
            "fixture": match.remote_id,
            "teams": [match.home_team.remote_id, match.away_team.remote_id],
            "corner_identity": sample.fixture.get("_corner_identity"),
            "kickoff": match.kickoff,
            "captured": sample.captured_at,
            "minute": sample.elapsed_minute,
            "period": sample.fixture.get("fixture", {}).get("status", {}).get("short"),
            "statistics": sample.team_statistics,
            "forecasts": sample.forecasts,
            "market": None
            if snapshot is None
            else {
                "id": snapshot.pk,
                "checked": snapshot.checked_at,
                "updated": snapshot.provider_updated_at,
                "minute": snapshot.provider_minute,
                "status": snapshot.quote_status,
                "quotes": snapshot.quotes,
                "candidate": snapshot.candidate,
            },
            "cards": None
            if cards is None
            else {
                "id": cards.pk,
                "version": cards.version,
                "baseline_ids": cards.baseline_fixture_ids,
                "average": cards.league_expected_total,
                "probabilities": cards.probabilities,
                "quiet_minute": cards.quiet_minute,
                "burst_cards": cards.burst_cards,
                "current": cards.current_cards,
                "remaining": cards.expected_remaining,
            },
        }


def metadata(cutoff, roster):
    predictions = MatchAnalysisSnapshot.objects.filter(
        kind=MatchAnalysisSnapshot.Kind.PREDICTION,
        captured_at__lt=cutoff,
        match_id__in=LiveMatchSample.objects.filter(captured_at__lt=cutoff).values(
            "match_id"
        ),
    ).values(
        "id",
        "match_id",
        "captured_at",
        "home_expected_corners",
        "away_expected_corners",
    )
    corners = (
        CornerAlert.objects.filter(created_at__lt=cutoff)
        .order_by("pk")
        .values(
            "id",
            "match_id",
            "sample_id",
            "created_at",
            "version",
            "side",
            "threshold",
            "probability",
        )
    )
    cards = (
        YellowCardAlert.objects.filter(created_at__lt=cutoff)
        .order_by("pk")
        .values("id", "match_id", "forecast__sample_id", "target", "created_at")
    )
    return {
        "version": VERSION,
        "cutoff": cutoff,
        "rules": rule_sources(),
        "roster": roster,
        "predictions": {p["match_id"]: p for p in predictions},
        "corner_alerts": list(corners),
        "yellow_alerts": list(cards),
        "unknown": [
            "worker_evaluation_time",
            "publish_market_alerts",
            "delivery_cooldown",
            "historical_config",
            "yellow_baseline_individual_values",
        ],
    }


def freeze(path, roster):
    # Publish only a complete file. A racing writer cannot replace it.
    with NamedTemporaryFile(dir=path.parent) as temp:
        with (
            transaction.atomic(),
            gzip.open(temp.name, "wt", encoding="utf-8") as stream,
        ):
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"
                    )
                    cursor.execute("SELECT statement_timestamp()")
                    cutoff = cursor.fetchone()[0]
            else:
                cutoff = timezone.now()
            for row in chain([metadata(cutoff, roster)], observations(cutoff)):
                stream.write(json.dumps(row, default=encode, sort_keys=True) + "\n")
        path.hardlink_to(temp.name)
