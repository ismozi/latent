import unittest, json
from unittest.mock import patch
import app, feed, core


class Radar(unittest.TestCase):
    def setUp(self):
        self.cfg = app.Config().model_dump()
        self.day = "2026-12-21"
        self.x = dict(
            id="test",
            symbol="DEMO",
            url="demo",
            floor=10,
            expiry="2027-01-19",
            filed="2026-12-10",
            amendments=[],
            dated=False,
            bars=[["2026-12-18", 8, 9]],
        )

    def test_blockers(self):
        self.assertFalse(core.inspect(self.x, self.day, self.cfg)["blocks"])
        for change in [
            dict(dated=True),
            dict(amendments=["new"]),
            dict(expiry="2026-12-22"),
            dict(bars=[]),
            dict(bars=[["2026-12-14", 8, 9]]),
            dict(filed="2026-12-18"),
            dict(floor=9.01),
        ]:
            self.assertTrue(
                core.inspect({**self.x, **change}, self.day, self.cfg)["blocks"]
            )

    def test_replay(self):
        rows = core.replay(self.cfg)
        self.assertEqual([r["net"] for r in rows if "net" in r], [6.19])
        self.assertEqual(rows[0]["opening"], 5.4)
        self.assertEqual(rows[5]["status"], "Ownership cutoff")

    def test_order(self):
        with patch.object(app, "state", app.initial()):
            x = core.inspect(self.x, self.day, self.cfg)
            self.assertTrue(app.queue(x))
            self.assertFalse(app.queue(x))
            order = dict(app.state["orders"][0], created=self.day)
            self.assertEqual(core.settle(order, x, self.day)["state"], "Queued")
            x["bars"].append(["2026-12-22", 10, 8])
            self.assertEqual(
                core.settle(order, x, "2026-12-23")["state"], "Missed limit"
            )
            x["bars"][-1][1] = 9.1
            self.assertEqual(core.settle(order, x, "2026-12-23")["opening"], 9.1)
            x["amendments"] = ["a"]
            self.assertEqual(
                core.settle(order, x, "2026-12-23")["state"], "Review required"
            )

    def test_budget(self):
        with patch.object(app, "state", app.initial()):
            app.state["settings"]["budget"] = 1000
            x = core.inspect(self.x, self.day, self.cfg)
            self.assertTrue(app.queue(x))
            self.assertFalse(app.queue(dict(x, id="2", symbol="SECOND")))

    def test_read(self):
        result = feed.terms(
            "purchase price not less than $ 9.95 per share expiry terms expire on January 19, 2027 odd lots of fewer than 100 shares"
        )
        self.assertEqual(result["floor"], 9.95)
        self.assertEqual(result["expiry"], "2027-01-19")


if __name__ == "__main__":
    unittest.main()
