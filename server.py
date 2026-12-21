"""Serve the Latent workspace. Use one process per SQLite file."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import csv
from functools import lru_cache
import io
import json
import math
import secrets
import sqlite3
import threading
import time
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from starlette.concurrency import run_in_threadpool

from experiments import factory
from radar import app as radar_app
from engine import discovery
from engine.lab import PROBLEMS, media
from engine.markets import catalog, matches
from engine.references import lookup, snapshot
from engine.search import LEVELS, evaluate, folds, observe, parse_table
from engine.transfer import infer

BASE = Path(__file__).resolve().parent
DB = Path(os.environ.get("LATENT_DB", BASE / "data" / "lab.db"))
WAKE = threading.Event()
STOP = threading.Event()


@contextmanager
def connect(write=False):
    con = sqlite3.connect(DB, timeout=15)
    con.row_factory = sqlite3.Row
    try:
        if write:
            con.execute("BEGIN IMMEDIATE")
        yield con
        con.commit()
    finally:
        con.close()


def enqueue(db, code, level, n, origin="Manual", seed=None, table=None, contents=None, title=None):
    task = table[0] if table else PROBLEMS[code]
    info = task.public()
    if title:
        info["title"] = title
    params = (
        code,
        level,
        n,
        origin,
        secrets.randbits(31) if seed is None else seed,
        json.dumps(info),
        contents,
        time.time(),
    )
    return db.execute(
        """INSERT INTO runs(code,level,n,origin,seed,task,contents,created)
        VALUES(?,?,?,?,?,?,?,?)""",
        params,
    ).lastrowid


def setup():
    DB.parent.mkdir(exist_ok=True, parents=True)
    with connect() as db:
        db.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY, code TEXT, level TEXT, n INTEGER, origin TEXT,
            seed INTEGER, task TEXT, contents TEXT, created REAL, finished REAL,
            status TEXT DEFAULT 'Queued', phase TEXT DEFAULT 'Queued', done INTEGER DEFAULT 0,
            result TEXT, error TEXT
        );
        CREATE TABLE IF NOT EXISTS config (
            id INTEGER PRIMARY KEY, enabled INTEGER, minutes INTEGER, next REAL
        );
        CREATE TABLE IF NOT EXISTS markets (id TEXT PRIMARY KEY, details TEXT);
        """)
        db.execute("UPDATE runs SET status='Queued',phase='Queued',done=0 WHERE status='Running'")
        if db.execute("SELECT 1 FROM config").fetchone() is None:
            db.execute("INSERT INTO config VALUES (1,1,60,?)", (time.time() + 3600,))
            for m in catalog():
                db.execute("INSERT INTO markets VALUES (?,?)", (m["id"], json.dumps(m)))
            # Populate the workspace by actually executing a reproducible benchmark suite.
            if os.getenv("LATENT_SEED_SIGNALS") == "1" and not os.environ.get("LATENT_SKIP_SUITE"):
                for i, code in enumerate([*reversed(PROBLEMS), *reversed(PROBLEMS)]):
                    level = "Stress" if i < 9 else "Mixed"
                    enqueue(
                        db,
                        code,
                        level,
                        [48, 96, 64, 80, 48, 64, 80][i % 7],
                        "Starter suite",
                        1975 + i,
                    )

        discovery.setup(db)


def table_of(row):
    if row["code"] == "custom":
        t = json.loads(row["task"])
        return parse_table(t["title"], t["question"], t["tags"], row["contents"])


def public(row, detail=False):
    obj = {
        k: row[k]
        for k in [
            "id",
            "code",
            "level",
            "n",
            "origin",
            "created",
            "finished",
            "status",
            "phase",
            "done",
            "error",
        ]
    }
    obj["task"] = json.loads(row["task"])
    if row["result"]:
        r = json.loads(row["result"])
        if detail:
            obj["seed"] = row["seed"]
            obj.update(r)
        else:
            obj.update({k: r[k] for k in ("accuracy", "correct", "lower", "baseline", "qualified")})
    return obj


def get_run(db, rid):
    row = db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
    if not row:
        raise HTTPException(404, "Experiment not found.")
    return row


def select_next(db):
    # Cover every combination. Break ties by proximity to the discovery threshold,
    # favoring problems for which the next batch may clarify a borderline result.
    tried = {(code, d): [] for code in PROBLEMS for d in LEVELS}
    for row in db.execute(
        "SELECT code,level,result FROM runs WHERE status='Complete' AND code!='custom'"
    ):
        key = row["code"], row["level"]
        if key in tried:
            tried[key].append(json.loads(row["result"])["accuracy"])

    def priority(key):
        seen = tried[key]
        related = [v for (c, _), values in tried.items() if c == key[0] for v in values]
        scores = seen or related or [0.70]
        return (len(seen), abs(sum(scores) / len(scores) - 0.70))

    return min(tried, key=priority)


def claim():
    with connect(True) as db:
        cfg = db.execute("SELECT * FROM config").fetchone()
        if cfg["enabled"] and time.time() >= cfg["next"]:
            code, level = select_next(db)
            enqueue(db, code, level, 80, "Autopilot")
            db.execute("UPDATE config SET next=?", (time.time() + cfg["minutes"] * 60,))
        row = db.execute("""SELECT id FROM runs WHERE status='Queued'
                          ORDER BY (origin='Manual') DESC, id LIMIT 1""").fetchone()
        if row:
            db.execute("UPDATE runs SET status='Running' WHERE id=?", (row["id"],))
            return get_run(db, row["id"])


class Cancelled(Exception):
    pass


def run_once(row):
    rid = row["id"]

    def update(stage, count):
        with connect(True) as db:
            if not db.execute(
                """UPDATE runs SET phase=?,done=? WHERE id=? AND status='Running'""",
                (stage, count, rid),
            ).rowcount:
                raise Cancelled()

    try:
        result = evaluate(row["code"], row["seed"], row["level"], row["n"], update, table_of(row))
        with connect(True) as db:
            db.execute(
                """UPDATE runs SET status='Complete',phase='Complete',done=n,finished=?,result=?
                WHERE id=? AND status='Running'""",
                (time.time(), json.dumps(result), rid),
            )
    except Cancelled:
        return
    except Exception as exc:  # noqa: BLE001 - isolate a failed job from the worker
        import traceback

        traceback.print_exc()
        with connect(True) as db:
            db.execute(
                """UPDATE runs SET status='Failed',error=?,finished=? WHERE id=? AND status='Running'""",
                (str(exc)[:300], time.time(), rid),
            )


def worker():
    while not STOP.is_set():
        discovery.tick(connect)
        row = claim()
        if row:
            run_once(row)
        else:
            WAKE.wait(3)
            WAKE.clear()


@asynccontextmanager
async def lifespan(app):
    setup()
    STOP.clear()
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    async with radar_app.life(radar_app.app):
        yield
    STOP.set()
    WAKE.set()
    thread.join(timeout=15)


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)


@app.middleware("http")
async def same_site(request: Request, call_next):
    if request.method not in ("GET", "HEAD"):
        if request.headers.get("x-latent") != "1":
            return JSONResponse({"detail": "Use the workspace client."}, status_code=403)
        limit = 12_000_000 if request.url.path.endswith("/predict") else 4_000_000
        if int(request.headers.get("content-length", "0")) > limit:
            return JSONResponse({"detail": "Request too large."}, status_code=413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/lab")
def dashboard():
    with connect() as db:
        db.execute("BEGIN")
        runs = [
            public(r)
            for r in db.execute("""SELECT id,code,level,n,origin,created,finished,
              status,phase,done,error,task,result FROM runs ORDER BY id DESC""")
        ]
        cfg = dict(db.execute("SELECT * FROM config").fetchone())
        markets = [json.loads(m[0]) for m in db.execute("SELECT details FROM markets")]
    return {
        "problems": {k: t.public() for k, t in PROBLEMS.items()},
        "runs": runs,
        "settings": cfg,
        "now": time.time(),
        "markets": markets,
        "matches": matches(runs, markets),
    }


class Settings(BaseModel):
    enabled: bool
    minutes: Literal[5, 15, 30, 60, 180, 360, 720, 1440]


@app.put("/api/settings")
def configure(s: Settings):
    with connect(True) as db:
        db.execute(
            "UPDATE config SET enabled=?,minutes=?,next=?",
            (s.enabled, s.minutes, time.time() + 60 * s.minutes),
        )
    WAKE.set()
    return {"ok": True}


class Experiment(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    code: str
    title: str = Field("", max_length=64)
    n: int = Field(64, ge=20, le=500)
    level: Literal["Clean", "Mixed", "Stress"] = "Mixed"
    contents: str = Field("", max_length=2_000_000)
    question: str = Field("", max_length=200)
    tags: str = Field("", max_length=180)


@app.post("/api/runs")
def create(spec: Experiment):
    table = None
    if spec.code == "custom":
        if not spec.title or not spec.question:
            raise HTTPException(422, "Give this experiment a name and a question.")
        try:
            table = parse_table(spec.title, spec.question, spec.tags, spec.contents)
        except ValueError as e:
            raise HTTPException(422, str(e))
    elif spec.code not in PROBLEMS:
        raise HTTPException(422, "Choose a problem from the library.")
    with connect(True) as db:
        if (
            db.execute(
                "SELECT count(*) FROM runs WHERE status='Queued' AND origin='Manual'"
            ).fetchone()[0]
            >= 10
        ):
            raise HTTPException(409, "The queue is full. Wait for a run to finish.")
        rid = enqueue(
            db,
            spec.code,
            "Imported" if table else spec.level,
            math.ceil(len(table[2]) * 0.4) if table else spec.n,
            table=table,
            contents=spec.contents if table else None,
            title=spec.title,
        )
    WAKE.set()
    return {"id": rid}


@app.get("/api/runs/{rid}")
def inspect(rid: int):
    with connect() as db:
        row = get_run(db, rid)
        output = public(row, True)
        if row["code"] == "custom":
            output["columns"] = table_of(row)[1]
        return output


@app.post("/api/runs/{rid}/cancel")
def cancel(rid: int):
    with connect(True) as db:
        if not db.execute(
            """UPDATE runs SET status='Cancelled',finished=? WHERE id=?
                       AND status IN ('Running','Queued')""",
            (time.time(), rid),
        ).rowcount:
            raise HTTPException(409, "This experiment has already finished.")
    return {"ok": True}


@app.get("/api/runs/{rid}/evidence/{index}")
def preview(rid: int, index: int):
    with connect() as db:
        row = get_run(db, rid)
    if not row["result"] or not 0 <= index < row["n"]:
        raise HTTPException(404, "Trial unavailable.")
    table = table_of(row)
    task, _, _, cases, _ = folds(row["code"], row["seed"], row["level"], row["n"], table)
    observation = observe(task, cases[index], row["level"])
    if table:
        return {"columns": table[1], "measurements": observation.tolist()}
    body, mime = media(row["code"], observation)
    return Response(body, media_type=mime)


@app.get("/api/runs/{rid}/export")
def export(rid: int):
    r = inspect(rid)
    if r["status"] != "Complete":
        raise HTTPException(409, "No results yet.")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "experiment",
            "seed",
            "conditions",
            "signal",
            "model",
            "trial",
            "prediction",
            "answer",
            "correct",
        ]
    )

    def cell(value):
        return "'" + value if value.startswith(("=", "-", "+", "@")) else value

    for i, (p, y) in enumerate(zip(r["guesses"], r["answers"])):
        w.writerow(
            [
                cell(r["task"]["title"]),
                r["seed"],
                r["level"],
                r["methods"][0]["signal"],
                r["methods"][0]["model"],
                i + 1,
                cell(r["task"]["labels"][p]),
                cell(r["task"]["labels"][y]),
                int(p == y),
            ]
        )
    return Response(
        buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="latent-{rid}.csv"'},
    )


class Market(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=2, max_length=72)
    buyer: str = Field(min_length=2, max_length=100)
    price: int = Field(ge=0, le=10_000_000)
    keywords: str = Field(min_length=3, max_length=220)
    use: str = Field(min_length=3, max_length=600)
    validation: str = Field(alias="validate", min_length=3, max_length=600)
    source: str = Field("", max_length=500)
    saved: bool = False

    @field_validator("source")
    @classmethod
    def validate_source(cls, v):
        if v and (urlparse(v).scheme not in {"http", "https"} or not urlparse(v).hostname):
            raise ValueError("Enter a valid http or https reference URL.")
        return v


@app.post("/api/markets")
def add_market(m: Market):
    return save_market(secrets.token_hex(8), m, create=True)


def save_market(mid, m, create=False):
    with connect(True) as db:
        if not create and not db.execute("SELECT 1 FROM markets WHERE id=?", (mid,)).fetchone():
            raise HTTPException(404, "Market not found.")
        db.execute(
            "INSERT INTO markets VALUES (?,?) ON CONFLICT(id) DO UPDATE SET details=excluded.details",
            (mid, json.dumps(dict(id=mid, **m.model_dump(by_alias=True)))),
        )
    return {"id": mid}


@app.put("/api/markets/{mid}")
def edit_market(mid: str, m: Market):
    return save_market(mid, m)


@app.post("/api/runs/{rid}/predict")
async def predict(rid: int, request: Request):
    with connect() as db:
        row = get_run(db, rid)
    if not row["result"] or row["code"] not in ("custom", "motor", "synth"):
        raise HTTPException(422, "Select a completed audio or tabular experiment.")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > (12_000_000 if row["code"] != "custom" else 32_768):
            raise HTTPException(413, "File too large.")
    try:
        method = json.loads(row["result"])["methods"][0]
        return await run_in_threadpool(infer, row, table_of(row), method, body)
    except ValueError as exc:
        raise HTTPException(422, str(exc))


@app.get("/api/references/{mid}")
def references(mid: str):
    return snapshot().get(mid)


class Query(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    term: str = Field(min_length=3, max_length=100)


@app.post("/api/awards")
def research(query: Query):
    try:
        return lookup(query.term)
    except (httpx.HTTPError, ValueError, KeyError):
        raise HTTPException(502, "USAspending is unavailable. Try again later.")


@lru_cache(maxsize=12)
def puzzle_set(seed: int):
    if not 0<=seed<=2_147_483_647:
        raise HTTPException(422, "Use a seed from 0 to 2147483647.")
    return factory.attempts(seed)


@app.get("/api/editions/{seed}/{file}")
def edition(seed: int, file: Literal["report.json","play.html","twinwake.zip"]):
    data=puzzle_set(seed)
    if file=="report.json":
        return data
    game=factory.edition(data)
    if file=="play.html":
        return Response(game,media_type="text/html")
    return Response(factory.archive(game),media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="twinwake-{seed}.zip"'})


app.include_router(discovery.attach(connect))
app.mount("/radar", radar_app.app)
app.mount("/", StaticFiles(directory=BASE / "dist", html=True, check_dir=False))

if __name__ == "__main__":
    import sys

    if "--seed" in sys.argv:
        setup()
        while (job := claim()) is not None:
            run_once(job)
    else:
        import uvicorn

        uvicorn.run(
            app,
            host=os.getenv("HOST", "0.0.0.0"),
            port=int(os.getenv("PORT", "3000")),
            access_log=False,
        )
