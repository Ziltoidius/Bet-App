"""One private SQLite database per run. Never initialize the web app's database."""

import json
import os
import sys

import django

from .fixtures import apply_events


def setup():
    os.environ.update(
        DJANGO_SETTINGS_MODULE="config.settings.test",
        DATABASE_URL="sqlite:///:memory:",
        JWT_AUTH_COOKIE_NAME="simulator",
    )
    django.setup()
    from . import engine  # noqa: PLC0415 - models require Django setup

    engine.initialize()
    return engine


def main():
    data = json.load(sys.stdin)
    rows = data["rows"]
    apply_events(rows, data["edits"])
    json.dump(setup().run(rows, data["favorite"]), sys.stdout)


if __name__ == "__main__":
    main()
