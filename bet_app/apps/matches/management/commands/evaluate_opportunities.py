import json
from collections import Counter
from collections import defaultdict

from django.core.management.base import BaseCommand

from bet_app.apps.matches.models import GoalAlert
from bet_app.apps.matches.models import GoalOpportunity


def evaluate():
    markets = defaultdict(list)
    alerts = (
        GoalAlert.objects.filter(sample__goaldecision__isnull=False)
        .select_related("sample__goaldecision")
        .order_by("sample__captured_at", "pk")
    )
    for alert in alerts:
        markets[
            alert.sample.goaldecision.policy_id, alert.fixture_id, alert.line
        ].append(alert)

    rows = []
    paired = set()
    opportunities = GoalOpportunity.objects.select_related("anchor").order_by("pk")
    for episode in opportunities:
        key = episode.policy_id, episode.fixture_id, episode.line
        reactions = markets.get(key, [])
        outcomes = {alert.outcome for alert in reactions}
        outcome = "unavailable"
        lead = None
        if reactions:
            paired.add(key)
            lead = (
                reactions[0].sample.captured_at - episode.anchor.captured_at
            ).total_seconds()
            outcome = outcomes.pop() if len(outcomes) == 1 else "conflicting"
        rows.append(
            {
                "episode": episode.pk,
                "policy": episode.policy_id,
                "fixture": episode.fixture_id,
                "line": str(episode.line),
                "state": episode.state,
                "reason": episode.reason,
                "origin": "reactive"
                if episode.reason == "REACTIVE_MATCH"
                else "candidate",
                "anchor": episode.anchor_id,
                "reactive_alerts": [alert.pk for alert in reactions],
                "lead_seconds": lead,
                "market_outcome": outcome,
            }
        )
    return {
        "episodes": len(rows),
        "by_origin_state_outcome": Counter(
            f"{row['origin']}/{row['state']}/{row['market_outcome']}" for row in rows
        ),
        "paired_markets": len(paired),
        "reactive_only_markets": len(markets) - len(paired),
        "rows": rows,
    }


class Command(BaseCommand):
    help = "Compare shadow episodes with reactive alerts on the same FT market."

    def handle(self, *args, **options):
        self.stdout.write(json.dumps(evaluate(), sort_keys=True))
