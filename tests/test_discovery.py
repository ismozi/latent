import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient

import server
from engine import discovery as lab
from engine.digital import BUILDERS, DOMAINS, correct, generate


class Digital(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(server.app, headers={"x-latent": "1"})

    def setUp(self):
        temp = self.enterContext(TemporaryDirectory(dir=server.BASE))
        self.enterContext(patch.object(server, "DB", Path(temp) / "workspace.db"))
        self.enterContext(patch.dict(os.environ, LATENT_SKIP_SUITE="", LATENT_SEED_SIGNALS=""))
        self.enterContext(patch.object(lab, "AUTO", False))
        server.setup()

    def post(self, route, body):
        r = self.client.post("/api/digital/" + route, json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def items(self):
        return self.client.get("/api/digital").json()["ideas"]

    def inspect(self, i):
        return self.client.get("/api/digital/ideas/" + str(i)).json()

    def test_trial_log(self):
        reports = {r["idea"]["kind"]: r for r in self.items() if r["submissions"]}
        self.assertEqual(len(reports), 5)
        self.assertEqual(sum(t["n"] for t in reports.values()), 68)
        matching = reports["archive"]
        self.assertEqual(
            [matching["submissions"][0]["hits"], matching["base"], matching["control"]],
            [27, 19, 17],
        )
        self.assertEqual(len(self.inspect(matching["id"])["sources"]["bank"]), 24)
        for row in reports.values():
            details = self.inspect(row["id"])["submissions"][0]["details"]
            self.assertEqual(sum(d["ok"] for d in details), row["submissions"][0]["hits"])
            self.assertEqual(sum(bool(d["control_ok"]) for d in details), row["control"] or 0)
            self.assertNotIn("details", row["submissions"][0])
        server.setup()
        self.assertEqual(len(self.items()), 9)

    def test_generation(self):
        for k in BUILDERS:
            for d in DOMAINS:
                for c in generate(k, d, 12, 42):
                    self.assertTrue(correct(k, c, c["answer"]))
                    self.assertFalse(correct(k, c, "?"))
                    if c["private"]:
                        self.assertTrue(correct(k, c, c["private"]["control"]))

    def test_answer_isolation(self):
        values = {
            "title": "Recover structure",
            "buyer": "Professional buyer",
            "format": "Return a code",
            "baseline": "No recovery",
            "cases": [
                {
                    "evidence": f"group {n}",
                    "answer": "unseen",
                    "baseline": "guess",
                    "proof": "secret",
                }
                for n in range(6)
            ],
        }
        i = self.post("import", values)["id"]
        trial = self.inspect(i)
        for key in ("unseen", "secret", "guess"):
            self.assertNotIn(key, json.dumps(trial))
        self.assertNotIn("cases", trial)
        self.assertIn("group 1", trial["prompt"])
        for hits in [4, 6]:
            self.post(
                f"ideas/{i}/submit",
                {"model": "test", "answers": ["Unseen"] * hits + ["other"] * (6 - hits)},
            )
        after = self.inspect(i)
        self.assertEqual([s["hits"] for s in after["submissions"]], [6, 4])
        self.assertEqual(after["base"], 0)
        self.assertEqual(
            self.client.post(
                "/api/digital/ideas/" + str(i) + "/submit", json={"model": "x", "answers": []}
            ).status_code,
            422,
        )

    def test_schedule(self):
        def due():
            with server.connect(True) as db:
                db.execute("UPDATE discovery SET due=0")

        due()
        lab.tick(server.connect)
        self.assertEqual(len(self.items()), 10)
        self.assertEqual(self.items()[0]["idea"]["kind"], "scope")
        lab.tick(server.connect)
        self.assertEqual(len(self.items()), 10)
        with server.connect(True) as db:
            db.execute("UPDATE discovery SET due=0,enabled=0")
        lab.tick(server.connect)
        self.assertEqual(len(self.items()), 10)
        for _ in range(11):
            self.post("transfer", {})
        self.assertEqual(len(self.items()), 21)
        self.assertEqual(self.client.post("/api/digital/transfer", json={}).status_code, 409)

    def test_ticket_csv(self):
        csv = (server.BASE / "public" / "tickets.csv").read_text()
        i = self.post("tickets", {"title": "History", "csv": csv})["id"]
        row = self.inspect(i)
        self.assertNotIn("sources", row)
        self.assertNotIn("details", row)
        self.post(f"ideas/{i}/submit", {"model": "control", "answers": ["NONE"] * 8})
        self.assertEqual(self.inspect(i)["submissions"][0]["hits"], 2)
        self.assertEqual(
            self.client.post(
                "/api/digital/tickets", json={"title": "Empty", "csv": "a,b\nhi,there"}
            ).status_code,
            422,
        )

    def test_connected_solver(self):
        i = self.post("simulate", {"kind": "witness", "domain": "saas", "count": 5})["id"]
        before = self.inspect(i)
        with patch.object(lab, "ask", return_value=["?"] * 5) as mock:
            self.post(f"ideas/{i}/solve", {})
            mock.assert_called_once_with(before["prompt"])
        self.assertEqual(self.inspect(i)["submissions"][0]["hits"], 0)
        self.assertNotIn("private", before)

    def test_pilot(self):
        entry = self.items()[0]
        i = entry["id"]
        self.assertEqual(self.client.put(f"/api/digital/ideas/{i}/save", json={}).status_code, 200)
        data = entry["assumptions"] | {"minutes": 64, "notes": "test note", "savedTime": 14}
        self.assertEqual(
            self.client.put(f"/api/digital/ideas/{i}/cost", json=data).status_code, 200
        )
        server.setup()
        row = self.inspect(i)
        self.assertTrue(row["saved"])
        self.assertEqual(row["assumptions"]["savedTime"], 14)
        self.assertNotIn("test note", self.post("propose", {"niche": "general"})["prompt"])
