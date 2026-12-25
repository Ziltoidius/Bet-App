"""Run through a local Django shell to create a compact, read-only replay input."""

import gzip
import json
import logging
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.db import connection
from django.db import transaction

from bet_app.apps.matches.models import LiveMatchSample
from bet_app.apps.matches.parity_archive import encode
from bet_app.apps.matches.parity_archive import observations


def export():
    if settings.SETTINGS_MODULE != "config.settings.local":
        msg = "Only local settings can export simulator data."
        raise RuntimeError(msg)
    folder = settings.BASE_DIR / "db_dumps"
    folder.mkdir(exist_ok=True)
    path = folder / "simulation.jsonl.gz"
    with (
        NamedTemporaryFile(dir=folder, delete=False) as temp,
        transaction.atomic(),
        gzip.open(temp.name, "wt") as out,
    ):
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            cursor.execute("SELECT statement_timestamp()")
            cutoff = cursor.fetchone()[0]
        samples = LiveMatchSample.objects.filter(captured_at__lt=cutoff).values_list(
            "pk",
            "fixture__goals",
            "fixture__fixture__status__extra",
            "fixture__teams__home__id",
            "fixture__teams__away__id",
            "match__home_team__name",
            "match__away_team__name",
        )
        scores = {pk: values for pk, *values in samples}
        count = 0
        for fixture, group in groupby(observations(cutoff), key=itemgetter("fixture")):
            rows = []
            for row in group:
                score, extra, home, away, name1, name2 = scores[row["id"]]
                row["score"] = score or {}
                row["extra"] = extra
                row["provider"] = [home, away]
                rows.append(row)
            data = {
                "id": str(fixture),
                "name": f"{name1} vs {name2}",
                "teams": [name1, name2],
                "rows": rows,
            }
            out.write(json.dumps(data, default=encode) + "\n")
            count += 1
    temp_path = Path(temp.name)
    temp_path.replace(path)
    logging.getLogger(__name__).info("Exported %s fixtures to %s", count, path)
    return count
