import csv
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import server
from engine import search
from engine.lab import PROBLEMS, media
from engine.markets import catalog, matches
from engine.references import snapshot
from engine.transfer import infer, read_wave

EXAMPLE = (server.BASE / "public/example.csv").read_text()


class Benchmarks(unittest.TestCase):
    def test_every_instrument_produces_decodable_evidence_and_scores(self):
        signatures = {"image/png": b"\x89PNG", "image/gif": b"GIF", "audio/wav": b"RIFF"}
        for code in PROBLEMS:
            with self.subTest(code=code):
                task, a, _, b, _ = search.folds(code, 376, "Stress", 20)
                self.assertFalse({case[0] for case in a} & {case[0] for case in b})
                raw, mime = media(code, search.observe(task, b[0], "Stress"))
                self.assertTrue(raw.startswith(signatures[mime]))
                result = search.evaluate(code, 376, "Stress", 20)
                self.assertEqual(result["total"], 20)
                self.assertEqual(
                    result["correct"],
                    sum(g == y for g, y in zip(result["guesses"], result["answers"])),
                )
                self.assertAlmostEqual(result["baseline"], 0.25)
                self.assertGreater(len(result["methods"]), 2)

    def test_hidden_answers_have_no_effect_on_search_or_predictions(self):
        code = "synth"
        args = code, 35, "Mixed", 40
        result = search.evaluate(*args)
        task, x, y, blind, hidden = search.folds(*args)
        replaced = (hidden + 1) % 4
        with patch.object(search, "folds", return_value=(task, x, y, blind, replaced)):
            changed = search.evaluate(*args)
        self.assertEqual(changed["methods"], result["methods"])
        self.assertEqual(changed["guesses"], result["guesses"])
        self.assertNotEqual(changed["answers"], result["answers"])
        self.assertFalse(changed["qualified"])

    def test_numeric_dataset(self):
        table = search.parse_table("sample", "Wear level?", "motor", EXAMPLE)
        a = search.evaluate("custom", 42, "Imported", 48, table=table)
        b = search.evaluate("custom", 42, "Imported", 48, table=table)
        self.assertEqual(a, b)
        self.assertEqual(a["total"], 48)
        self.assertEqual(a["practice"], 72)
        for bad in [
            EXAMPLE.replace("answer", "wrong"),
            EXAMPLE.replace("4.33", "nan"),
            EXAMPLE + EXAMPLE.splitlines()[1] + "\n",
            EXAMPLE[:80],
        ]:
            with self.assertRaises(ValueError):
                search.parse_table("bad", "label", "", bad)

    def test_random_labels_fail_discovery(self):
        gen = np.random.default_rng(987)
        content = "x,y,answer\n" + "".join(
            f"{a},{b},{c}\n" for a, b, c in gen.random((500, 3)) * [1, 1, 4] for c in [int(c)]
        )
        table = search.parse_table("noise", "random?", "", content)
        result = search.evaluate("custom", 123, "Imported", 200, table=table)
        self.assertFalse(result["qualified"])
        self.assertLess(result["accuracy"], 0.4)

    def test_signal_transfer(self):
        for code in ["synth", "motor"]:
            task, _, _, blind, _ = search.folds(code, 11, "Mixed", 20)
            observation = search.observe(task, blind[0], "Mixed")
            wav = media(code, observation)[0]
            r = search.evaluate(code, 11, "Mixed", 20)
            out = infer(
                {"code": code, "seed": 11, "level": "Mixed", "n": 20}, None, r["methods"][0], wav
            )
            self.assertIn(out["prediction"], task.labels)
            if code == "synth":
                self.assertEqual(len(out["energy"]), 42)
        with self.assertRaises(ValueError):
            read_wave(b"corrupt", "synth")

    def test_match_threshold_and_term_overlap(self):
        run = {
            "id": 1,
            "task": PROBLEMS["synth"].public(),
            "baseline": 0.25,
            "lower": 0.7,
            "qualified": False,
        }
        self.assertFalse(matches([run], catalog()))
        run["qualified"] = True
        self.assertEqual(matches([run], catalog())[0]["title"], "Synth diagnostics")
        run["task"] = {"tags": "", "title": "other"}
        self.assertFalse(matches([run], catalog()))
        self.assertTrue(
            all(
                a["url"].startswith("https://www.usaspending.gov/award/")
                for record in snapshot().values()
                for a in record["awards"]
            )
        )


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=server.BASE)
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(server, "DB", Path(temp.name) / "test.db"))
        self.enterContext(patch.dict(os.environ, LATENT_SKIP_SUITE="1"))
        server.setup()

    def test_blinding_restart_cancellation_and_export(self):
        experiment = server.Experiment(code="echo", n=20)
        rid = server.create(experiment)["id"]
        row = server.claim()
        current = server.inspect(rid)
        for key in ("seed", "answers", "guesses", "methods"):
            self.assertNotIn(key, current)
        server.setup()
        row = server.claim()
        self.assertEqual(row["id"], rid)
        server.run_once(row)
        self.assertEqual(server.inspect(rid)["status"], "Complete")
        self.assertEqual(len(list(csv.reader(io.StringIO(server.export(rid).body.decode())))), 21)
        second = server.create(experiment)["id"]
        row = server.claim()
        server.cancel(second)
        server.run_once(row)
        self.assertEqual(server.inspect(second)["status"], "Cancelled")

    def test_autopilot(self):
        server.configure(server.Settings(enabled=False, minutes=5))
        with server.connect(True) as db:
            db.execute("UPDATE config SET next=0")
        self.assertIsNone(server.claim())
        server.configure(server.Settings(enabled=True, minutes=5))
        with server.connect(True) as db:
            db.execute("UPDATE config SET next=0")
        first = server.claim()
        self.assertEqual(first["origin"], "Autopilot")
        self.assertIsNone(server.claim())
        server.run_once(first)
        with server.connect() as db:
            self.assertNotEqual(server.select_next(db), (first["code"], first["level"]))

    def test_saved_lead_and_import_persist(self):
        spec = server.Experiment(
            code="custom", title="Wear", question="Fault?", tags="motor", contents=EXAMPLE
        )
        rid = server.create(spec)["id"]
        server.run_once(server.claim())
        lead = server.Market(**dict(catalog()[0], saved=True))
        server.edit_market("0", lead)
        server.setup()
        self.assertTrue(next(m for m in server.dashboard()["markets"] if m["id"] == "0")["saved"])
        info = server.inspect(rid)
        self.assertEqual(info["total"], 48)
        self.assertNotIn("answer", server.preview(rid, 0)["columns"])
        self.assertNotIn("contents", info)


if __name__ == "__main__":
    unittest.main()
