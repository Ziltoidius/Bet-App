"""Run independently with python -m simulator.checks to isolate Django settings."""

import json
import unittest

from .fixtures import apply_events
from .fixtures import catalog
from .fixtures import synthetic
from .worker import setup


class SimulatorChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = setup()

    def tearDown(self):
        for model in (
            self.engine.GoalSample,
            self.engine.GoalOpportunity,
            self.engine.GoalPolicyRevision,
        ):
            assert not model.objects.exists()

    def test_determinism_and_edit(self):
        rows = synthetic("pressure")["rows"]
        base = self.engine.run(rows, "home")
        assert [f["action"] for f in base[62:65]] == ["candidate", "armed", "confirmed"]
        apply_events(rows, [{"index": 64, "side": "home", "kind": "goal"}])
        changed = self.engine.run(rows, "home")
        assert changed[:64] == base[:64]
        assert changed[64]["action"] == "invalidated"
        assert self.engine.run(synthetic("pressure")["rows"], "home") == base

    def test_archive(self):
        archive = catalog()
        if not archive:
            self.skipTest("Optional local archive missing")
        line = next(iter(archive.values()))[1]
        rows = json.loads(line)["rows"]
        base = self.engine.run(rows, "unknown")
        apply_events(rows, [{"index": 0, "side": "away", "kind": "goal"}])
        changed = self.engine.run(rows, "unknown")
        assert base != changed
        assert self.engine.run(json.loads(line)["rows"], "unknown") == base

    def test_scenarios(self):
        def frames(key):
            return self.engine.run(synthetic(key)["rows"], "home")

        assert frames("expiry")[65]["action"] == "expired"
        assert frames("swap")[64]["rules"]["Corner V3"]["status"] == "BLOCKED"
        assert frames("cards")[59]["rules"]["Yellow cards V3"]["status"] == "MATCHED"
        assert not any(
            rule["status"] == "MATCHED"
            for f in frames("quiet")
            for rule in f["rules"].values()
        )


if __name__ == "__main__":
    unittest.main()
