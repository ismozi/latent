import io
import json
import zipfile
from unittest import TestCase

from fastapi.testclient import TestClient

import server
from experiments import factory, prize, tenders, validate


class OperatorTests(TestCase):
    def test_game(self):
        edition = json.loads((factory.OUT / "levels.json").read_text())
        self.assertEqual(json.loads(json.dumps(factory.attempts())), edition)
        for board in edition["levels"]:
            validate.check_level(board)
        with zipfile.ZipFile(factory.OUT / "twinwake.zip") as game:
            self.assertEqual(game.namelist(), ["index.html"])
            self.assertEqual(game.read("index.html"), (factory.OUT / "twinwake.html").read_bytes())

    def test_edition_download(self):
        client = TestClient(server.app)
        for path in ["-1/report.json", "655/unknown"]:
            self.assertEqual(client.get("/api/editions/" + path).status_code, 422)
        prefix = "/api/editions/132/"
        report = client.get(prefix + "report.json").json()
        self.assertEqual(len(report["levels"]), 48)
        with zipfile.ZipFile(io.BytesIO(client.get(prefix + "twinwake.zip").content)) as game:
            self.assertEqual(game.read("index.html").decode(), factory.edition(report))
            self.assertEqual(game.read("index.html"), client.get(prefix + "play.html").content)

    def test_cutoff_detection(self):
        for o in json.loads(tenders.DEST.read_text())["offers"]:
            clause = tenders.cutoff_clause(o["excerpt"])
            self.assertEqual(clause[0] if clause else None, o.get("ownBy"))
            if o["ticker"] == "UTMD":
                self.assertEqual(o["ownBy"], "2026-09-21")
                self.assertIsNone(tenders.replay(o, fee=0, days=10))

    def test_tenders(self):
        sample = json.loads(tenders.DEST.read_text())["offers"]
        for row in sample:
            for day, _ in row["window"]:
                self.assertGreater(day, row["filed"])
                self.assertLess(day, row["expiry"])
        closed = [o for o in sample if "final" in o]
        self.assertEqual(len(closed), 7)
        self.assertFalse(any(tenders.replay(o) for o in closed))
        matches = [tenders.replay(o, days=10) for o in closed]
        self.assertEqual(
            [m for m in matches if m],
            [dict(symbol="YEXT", entry=5.34, day="2026-02-12", floor=15.06, net=15.06)],
        )
        self.assertEqual(
            round(sum(99 * (o["final"] - o["window"][0][1] * 1.001) - 25 for o in closed), 2), -125.87
        )
        # Results cannot influence entry.
        for row in closed:
            self.assertEqual(
                bool(tenders.replay(row, days=10)), bool(tenders.replay({**row, "final": 1000}, days=10))
            )

    def test_lossless(self):
        for codec in ["Bzip2", "Deflate", "LZMA", "Zstd 9", "Zstd 19"]:
            indices = list(range(len(prize.PHRASES)))
            for sample in (bytes(range(256)), b" ".join(prize.PHRASES) * 10, b""):
                frame = prize.encode(sample, codec, indices)
                self.assertEqual(sample, prize.decode(frame, codec, indices))

    def test_measured_archive(self):
        r = json.loads(prize.DEST.read_text())
        self.assertEqual(len(r["blocks"]), 125)
        self.assertEqual(
            sum(x for x, _ in r["blocks"]) + len(json.dumps(r["best"]).encode()) + 1, r["archive"]
        )
        self.assertGreater(r["archive"], r["ceiling"])
        self.assertEqual(r["best"], min(r["trials"], key=lambda t: t["bytes"]))
