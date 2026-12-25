import json
from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from bet_app.apps.matches.parity_archive import freeze
from bet_app.apps.matches.parity_replay import review


class Command(BaseCommand):
    help = "Freeze or replay the P4 legacy evidence archive."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group(required=True)
        mode.add_argument("--freeze", type=Path)
        mode.add_argument("--archive", type=Path)
        parser.add_argument("--roster", type=Path)

    def handle(self, *args, **options):
        path = options["freeze"] or options["archive"]
        try:
            if options["freeze"]:
                if path.exists():
                    raise FileExistsError(path)
                roster = []
                if options["roster"]:
                    data = json.loads(options["roster"].read_text())
                    roster = [entry["fixture"] for entry in data.values()]
                freeze(path, roster)
            elif options["roster"]:
                msg = "Use --roster only when freezing."
                raise CommandError(msg)
            self.stdout.write(json.dumps(review(path), sort_keys=True))
        except (OSError, ValueError, KeyError, EOFError, StopIteration) as exc:
            msg = f"Cannot process P4 archive {path}: {exc}"
            raise CommandError(msg) from exc
