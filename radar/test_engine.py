import json
import unittest
from pathlib import Path

import numpy as np

import engine
import learner
import research as r


class Tests(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(len(r.rules()), 160)
        self.assertEqual(len(r.TICKERS), 41)
        for name, m in engine.baseline.items():
            self.assertFalse(m["approved"])
            for x in m["test"]["trades"]:
                self.assertLess(x["signal"], x["entry"])
                self.assertLess(x["entry"], x["exit"])
                self.assertLess(x["exit"], r.SPLITS[-1][1])
                self.assertGreaterEqual(x["signal"], r.SPLITS[-1][0])
                self.assertAlmostEqual(x["gross"] - r.fees(x["days"]), x["net"], delta=0.002)

    def test_ledger(self):
        row = engine.current()["signals"][0]
        x = dict(
            row,
            trigger=True,
            rollingHit=False,
            ml=0,
            rule=[21, 2, 2, 1],
            date="2026-01-09",
            long="A",
            short="B",
            legs=["A", "B"],
        )
        days = ["2026-01-09", "2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15"]
        raw = {s: {d: [10] * 4 for d in days} for s in ["SPY", "A", "B"]}
        o = engine.ledger([], [x], raw, days[1])
        self.assertEqual(len(o), 1)
        self.assertEqual(o[0]["status"], "Waiting")
        only = {s: {d: a for d, a in hist.items() if d <= days[2]} for s, hist in raw.items()}
        p = engine.ledger(o, [x], only, days[2])
        self.assertEqual(p[0]["entry"], days[2])
        self.assertEqual(p[0]["status"], "Measuring")
        finished = engine.ledger(p, [], raw, "2026-01-16")
        self.assertEqual(finished[0]["exit"], days[4])
        self.assertEqual(finished[0]["net"], -round(r.fees(2), 2))
        del raw["A"][days[3]]
        self.assertEqual(engine.ledger(p, [], raw, "2026-01-16")[0]["status"], "Missing data")

    def test_scores(self):
        d = [str(i) for i in range(120)]
        raw = {s: {day: (1.0, 1.0, 1.0, 1.0) for day in d} for s in ["A", "B", "NAV"]}
        raw["A"][d[-1]] = [2] * 4
        pair = r.Pair(["A", "B"], raw, d)
        self.assertGreater(pair.scores(10)[-1], 1.0)
        self.assertEqual(pair.scores(10)[-2], 0.0)
        self.assertEqual(r.Pair(["A", "B", "NAV"], raw, d).scores(10)[-1], 0.0)
        model = learner.read()
        self.assertIsNone(learner.predict(model, np.full(26, np.nan)))
        self.assertTrue(np.isfinite(learner.predict(model, np.zeros(26))))

    def test_outage(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch

        with (
            TemporaryDirectory() as f,
            patch.object(engine, "REPORT", Path(f) / "snapshot.json"),
            patch.object(engine.events, "collect", return_value={"rows": []}),
            patch.object(engine.events, "enrich", return_value={"rows": []}),
            patch.object(engine.contracts, "launch") as scanner,
            patch.object(r, "load", return_value=({}, ["feed unavailable"])),
        ):
            prior = engine.current()
            engine.refresh()
            current = engine.current()
            scanner.assert_called_once_with([])
            self.assertIn("retained", current["error"])
            self.assertEqual(prior["at"], current["at"])
            self.assertEqual(prior["signals"], current["signals"])

    def test_discovery(self):
        archive = json.loads(Path("discovered.json").read_text())
        self.assertEqual(archive["tested"], 509)
        original = {tuple(sorted(t[:2])) for items in r.UNIVERSE.values() for t in items}
        for row in archive["picks"]:
            self.assertNotIn(tuple(row["legs"]), original)
            self.assertTrue(all(t["signal"] > archive["end"] for t in row["test"]["trades"]))
        self.assertTrue(
            all(not x.startswith("X") or x == "XLU" for p in archive["picks"] for x in p["legs"])
        )

    def test_examples(self):
        events = json.loads(Path("filings.json").read_text())["rows"]
        row = next(x for x in events if x["symbol"] == "RXO")
        self.assertEqual(len(row["choices"]), 3)
        self.assertAlmostEqual(row["choices"][0]["value"], 17.25 + 0.0856 * row["buyerPrice"], places=3)


if __name__ == "__main__":
    unittest.main()
