import json
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

import contracts as lab


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((Path(__file__).parent / "contract_examples.json").read_text())
        cls.cases = {c["symbol"]: c for c in cls.data["cases"]}

    def test_all_formulas_and_provenance(self):
        for c in self.cases.values():
            lab.sample(c["formula"], c["naive"], c["q"], c["x"])
            for e in c["evidence"]:
                self.assertLessEqual(e["date"], c["date"])
                self.assertTrue(e["url"].startswith("https://www.sec.gov/Archives/"))
                self.assertGreaterEqual(e["start"], 0)

    def test_proration(self):
        c = self.cases["RXO"]
        s = lab.sample(c["formula"], c["naive"], 1, 0.6, entry=29.40, cost=0.15, fraction=True)
        self.assertAlmostEqual(s["point"]["rule"], 28.513488)
        self.assertAlmostEqual(s["paper"]["net"], -1.036512)
        self.assertEqual(s["paper"]["first"], 5)
        self.assertAlmostEqual(s["quantity"]["trace"][4]["rule"], 3 * 30.25 + 2 * 0.1992 * 143.14)
        self.assertAlmostEqual(s["market"]["trace"][-1]["rule"], 30.25)
        self.assertTrue(any(l["date"] < c["date"] for l in c["links"]))
        with self.assertRaises(ValueError):
            lab.sample("q", "x", x=1.1, fraction=True)

    def test_price_floor_and_outcome(self):
        c = self.cases["UWMC"]
        f = lab.compile_rule(c["formula"])[0]
        self.assertEqual(f(1, Fraction("1.59")), 2)
        self.assertEqual(f(1, 4), Fraction("3.40"))
        self.assertTrue(
            any(
                "final subscription price is $2.00" in e["quote"] and e["date"] > c["date"]
                for e in c["links"]
            )
        )
        self.assertNotIn("final subscription price is", lab.prompt(c["evidence"]))

    def test_order(self):
        for name in ["CLM", "CRF"]:
            c = self.cases[name]
            f = lab.compile_rule(c["formula"])[0]
            self.assertEqual([f(i, 1) for i in range(1, 7)], [1, 1, 1, 2, 2, 2])
        self.assertEqual(lab.compile_rule(self.cases["KLXE"]["formula"])[0](200, 1), 777)

    def test_warrant(self):
        c = self.cases["AXM"]
        f = lab.compile_rule(c["formula"])[0]
        self.assertEqual(f(1, Fraction("51.28")), 0)
        self.assertEqual(f(1, 60), 3859851 * Fraction("8.72") / 60)
        self.assertEqual(f(1, 0), 0)

    def test_unseen_composition(self):
        text = "the lesser of (i) the product of 0.7 and the sum of Reference and $7, and (ii) $11"
        expr = lab.arithmetic_words(text, "Reference")
        f = lab.compile_rule(expr)[0]
        self.assertEqual(f(1, 1), Fraction("5.6"))
        self.assertEqual(f(1, 100), 11)
        with self.assertRaises(ValueError):
            lab.arithmetic_words(text + " except when unavailable", "Reference")

    def test_counterexample(self):
        c = self.cases["AXM"]
        proposal = dict(formula="(3859851 * (x - 51.28)) / x")
        self.assertIn("51.27", lab.adversary(c, proposal)["rejected"])
        self.assertGreater(lab.adversary(c, dict(formula=c["formula"]))["comparisons"], 0)
        self.assertIn("rejected", lab.adversary(c, dict(formula="q/0")))

    def test_nested_document(self):
        d = lab.analyze(
            [
                "The cash amount shall equal the lesser of (i) the product of 0.7 and the sum of the closing price and $7, and (ii) $11."
            ],
            False,
        )
        self.assertEqual(d["cases"][0]["formula"], "min((0.7*(x+7)),11)")

    def test_model_archive(self):
        trials = json.loads((Path(__file__).parent / "model_trials.json").read_text())
        self.assertEqual(len(trials), 28)
        for t in trials:
            answer = lab.validate(t["output"], t["evidence"])
            if t["mode"] == "selected":
                answer = lab.adversary(self.cases[t["symbol"]], answer)
            self.assertEqual("rejected" in answer, "rejected" in t["result"])
        self.assertEqual(sum("rejected" in t["result"] for t in trials), 24)

    def test_private(self):
        with patch.object(lab.feed, "get", side_effect=AssertionError("unexpected request")):
            d = lab.analyze(
                [
                    "The subscription price per share will equal the lesser of $12.00 and 63% of the average market price.",
                    "Additional eligibility restrictions apply.",
                ],
                False,
            )
        self.assertEqual(len(d["cases"]), 1)
        self.assertEqual(d["cases"][0]["formula"], "min(12.00, 0.63*x)")
        self.assertEqual(len(d["evidence"]), 2)
        self.assertNotIn("job", d)

    def test_model_limits(self):
        ev = [{"quote": "7% of market price, but at least $3."}]

        def check(f, g="0.07*x"):
            return lab.validate(
                json.dumps(dict(meaning="per unit", test="check", formula=f, naive=g)), ev
            )

        self.assertIn("formula", check("max(3,0.07*x)"))
        for f in ["max(4,x)", "0.07*x", "3", "exec(x)", "q/0"]:
            self.assertIn("rejected", check(f))

    def test_untrusted(self):
        for formula in [
            "foo",
            "()",
            "x.real",
            "q**q",
            "abs(x,1)",
            "1e100",
            "9" * 95,
            "q[0]",
            "open(x)",
            "__import__('os')",
            "1 if x is q else 0",
        ]:
            with self.assertRaises(ValueError, msg=formula):
                lab.compile_rule(formula)

    def test_cash_guard(self):
        ev = [
            dict(form="excerpt", date="", url="", text=c["quote"]) for c in self.cases["RXO"]["evidence"]
        ]
        d = dict(ev[0], buyerPrice=141, buyer="Y", quoteDate="test", price=20)
        self.assertEqual(len(lab.grounded([d, *ev[1:]])), 1)
        self.assertFalse(lab.grounded([d, *ev[2:]]))


if __name__ == "__main__":
    unittest.main()
