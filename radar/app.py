import json
import os
import threading
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

if __package__:
    from . import contracts, engine, feed
    from .core import ROOT, days, inspect, replay, settle
else:
    import contracts
    import engine
    import feed
    from core import ROOT, days, inspect, replay, settle
import uvicorn


class Config(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    fee: float = Field(25, ge=0, le=1000)
    bps: float = Field(10, ge=0, le=1000)
    rate: float = Field(5, ge=0, le=100)
    minimum: float = Field(0, ge=0, le=10000)
    budget: float = Field(2500, ge=0, le=1000000)
    auto: bool = False


def now():
    return datetime.now(UTC)


db = Path(os.environ.get("RADAR_STATE", ROOT / "state.json"))
lock = threading.RLock()
stop = threading.Event()
busy = False


def initial():
    return dict(
        snapshot=json.loads((ROOT / "sample.json").read_text()),
        orders=[],
        log=[],
        settings=Config().model_dump(),
        error="",
        last=0,
    )


state = json.loads(db.read_text()) if db.exists() else initial()


def save():
    temp = db.with_suffix(".tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False))
    temp.replace(db)


def log(msg):
    state["log"] = [dict(at=now().isoformat(), text=msg), *state["log"][:149]]


def candidates():
    rows = [inspect(x, str(now().date()), state["settings"]) for x in state["snapshot"]["rows"]]
    for r in rows:
        if (
            state["error"]
            or (now() - datetime.fromisoformat(state["snapshot"]["at"])).total_seconds() > 86400
        ):
            r["blocks"].append("Scan required")
    return sorted(rows, key=lambda r: (bool(r["blocks"]), -r.get("net", -99999)))


def queue(x):
    if x["blocks"] or any(
        o["symbol"] == x["symbol"] and o["state"] in ["Queued", "Paper position", "Review required"]
        for o in state["orders"]
    ):
        return False
    if any(o["id"] == x["id"] and o["quote"] == x["bars"][-1][0] for o in state["orders"]):
        return False
    reserved = sum(
        o["reserve"]
        for o in state["orders"]
        if o["state"] in ["Queued", "Paper position", "Review required"]
    )
    reserve = state["settings"]["budget"] - reserved
    limit = min(
        x["limit"],
        int((reserve - state["settings"]["fee"]) * 100 / (99 * (1 + state["settings"]["bps"] / 10000)))
        / 100,
    )
    if limit < x["bars"][-1][2]:
        return False
    order = {k: x[k] for k in ["id", "symbol", "floor", "expiry", "url"]}
    order.update(
        limit=limit,
        created=str(now().date()),
        quote=x["bars"][-1][0],
        state="Queued",
        settings=state["settings"].copy(),
        reserve=round(limit * 99 * (1 + state["settings"]["bps"] / 10000) + state["settings"]["fee"], 2),
    )
    state["orders"].append(order)
    log(f"{x['symbol']} · queued for a later session in the simulator")
    return True


def refresh():
    global busy
    try:
        snapshot = feed.scan()
        if not snapshot["documents"]:
            raise ValueError("No filings returned")
        with lock:
            state.update(snapshot=snapshot, error="")
            rows = {x["id"]: x for x in snapshot["rows"]}
            log(
                f"Checked {snapshot['documents']} SEC documents and {snapshot['amendments']} amendment documents"
            )
            for i, o in enumerate(state["orders"]):
                updated = settle(o, rows.get(o["id"]), str(now().date()))
                if updated != o:
                    log(o["symbol"] + " · " + updated["state"])
                state["orders"][i] = updated
            for x in candidates():
                if not x["blocks"]:
                    log(f"{x['symbol']} · passes price screen at {x['bars'][-1][0]} close")
                    if state["settings"]["auto"]:
                        queue(x)
    except Exception as e:
        with lock:
            state["error"] = "Feed unavailable · " + type(e).__name__ + " · prior scan retained"
            log(state["error"])
    finally:
        with lock:
            busy = False
            state["last"] = time.time()
            save()


def launch():
    global busy
    with lock:
        if busy or time.time() - state["last"] < 60:
            return False
        busy = True
        threading.Thread(target=refresh, daemon=True).start()
        return True


def loop():
    while not stop.is_set():
        if time.time() - state["last"] >= (900 if state["error"] else 21600):
            launch()
        stop.wait(60)


@asynccontextmanager
async def life(app):
    engine.stop.clear()
    threading.Thread(target=engine.loop, daemon=True).start()
    stop.clear()
    threading.Thread(target=loop, daemon=True).start()
    yield
    stop.set()
    engine.stop.set()


app = FastAPI(lifespan=life, docs_url=None, redoc_url=None)


@app.middleware("http")
async def guard(req: Request, call_next):
    if req.method != "GET" and req.headers.get("x-radar") != "paper":
        return JSONResponse({}, 403)
    resp = await call_next(req)
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/")
def home():
    return FileResponse(ROOT / "desk.html")


@app.get("/tenders")
def tenders():
    return FileResponse(ROOT / "index.html")


@app.get("/contracts")
def contract_page():
    return FileResponse(ROOT / "contracts.html")


@app.get("/contract-trials")
def trials():
    return FileResponse(ROOT / "model_trials.json")


@app.get("/contract-data")
def contract_data():
    return contracts.current()


class Reading(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=4)
    model: bool = False


@app.post("/contracts/analyze")
def analyze_contract(body: Reading):
    if any(not t.strip() for t in body.texts) or sum(map(len, body.texts)) > 120000:
        raise HTTPException(422, "Use 1–4 nonempty excerpts totaling at most 120,000 characters.")
    try:
        return contracts.analyze(body.texts, body.model)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/contracts/job/{token}")
def get_job(token: str):
    if token not in contracts.jobs:
        raise HTTPException(404, "Request expired.")
    return contracts.jobs[token]


class Experiment(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    formula: str = Field(max_length=180)
    naive: str = Field(max_length=180)
    q: int = Field(ge=1, le=1000000)
    x: float = Field(ge=0, le=1000000)
    fraction: bool = False
    entry: float | None = Field(None, ge=0, le=1000000)
    cost: float = Field(0, ge=0, le=1000000)


@app.post("/contracts/test")
def experiment(body: Experiment):
    try:
        return contracts.sample(
            body.formula,
            body.naive,
            body.q,
            body.x,
            fraction=body.fraction,
            entry=body.entry,
            cost=body.cost,
        )
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.get("/research")
def report():
    return JSONResponse(engine.status())


@app.post("/refresh")
def research():
    if not engine.launch():
        raise HTTPException(409, "A scan is running or was attempted within the past five minutes.")
    return True


@app.get("/journal")
def journal():
    records = engine.HOME / "journal.jsonl"
    if records.exists():
        return FileResponse(records, filename="observations.jsonl")
    return JSONResponse(
        engine.current(), headers={"Content-Disposition": "attachment; filename=first-observations.json"}
    )


@app.get("/radar.zip")
def download():
    return FileResponse(ROOT / "radar.zip", filename="radar.zip")


@app.get("/state")
def view():
    with lock:
        rows = candidates()
        return JSONResponse(
            dict(
                **state, busy=busy, rows=rows, history=replay(state["settings"]), today=str(now().date())
            )
        )


@app.post("/scan")
def scan():
    if not launch():
        raise HTTPException(409, "A scan is running or was run within the last minute.")
    return True


@app.post("/settings")
def settings(c: Config):
    with lock:
        state["settings"] = c.model_dump()
        log("Screen settings updated")
        save()
    return True


@app.post("/queue/{key}")
def add(key: str):
    with lock:
        x = next((x for x in candidates() if x["id"] == key), None)
        if busy or not x or not queue(x):
            raise HTTPException(
                409, "Check blockers, available budget, pending scan or duplicate order."
            )
        save()
    return True


@app.post("/cancel/{i}")
def cancel(i: int):
    with lock:
        if not 0 <= i < len(state["orders"]) or state["orders"][i]["state"] not in [
            "Queued",
            "Review required",
        ]:
            raise HTTPException(409, "Order cannot be canceled.")
        state["orders"][i]["state"] = "Canceled"
        log("Canceled paper order")
        save()
    return True


class Exit(BaseModel):
    price: float = Field(ge=0, le=100000, allow_inf_nan=False)


@app.post("/resolve/{i}")
def close(i: int, e: Exit):
    with lock:
        if not 0 <= i < len(state["orders"]) or state["orders"][i]["state"] != "Paper position":
            raise HTTPException(409, "No open position")
        o = state["orders"][i]
        cfg = o["settings"]
        net = (
            99
            * (
                e.price
                - o["opening"]
                * (1 + cfg["bps"] / 10000 + days(o["day"], str(now().date())) * cfg["rate"] / 36500)
            )
            - cfg["fee"]
        )
        o.update(state="Manual exit", exit=e.price, net=round(net, 2))
        log(o["symbol"] + " · manually closed simulation")
        save()
    return True


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "3001")),
        access_log=False,
    )
