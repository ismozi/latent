"""Run local research and preserve a timestamped record of prospective predictions."""

import datetime as dt
import json
import os
import threading
import time
from pathlib import Path

if __package__:
    from . import contracts, discover, events, learner
    from . import research as r
else:
    import contracts
    import discover
    import events
    import learner
    import research as r
ROOT = r.ROOT
HOME = Path(os.getenv("LATENT_RESEARCH_DIR", ROOT / "cache"))
HOME.mkdir(exist_ok=True, parents=True)
REPORT = HOME / "report.json"
baseline = json.loads((ROOT / "models.json").read_text())
mutex = threading.RLock()
running = False
phase = ""
stop = threading.Event()


def today():
    return dt.datetime.now(dt.UTC).date()


def stamp():
    return dt.datetime.now(dt.UTC).isoformat()


def json_file(p, default):
    return json.loads(p.read_text()) if p.exists() else default


def shift(day, days):
    return str(dt.date.fromisoformat(day) + dt.timedelta(days=days))


def save(data):
    f = REPORT.with_suffix(".new")
    f.write_text(json.dumps(data, allow_nan=False))
    f.replace(REPORT)


def evolve(groups, date):
    # Fit on two years, rank the eight finalists on a subsequent year. No future test assumed.
    cut = shift(date, -365)
    result = {}
    for family, pairs in groups.items():
        train = sorted(
            [(r.stats(r.positions(pairs, rule, (shift(cut, -730), cut))), rule) for rule in r.rules()],
            key=lambda a: a[0]["score"],
            reverse=True,
        )
        finalists = [
            dict(rule=rule, fit=t, validation=r.stats(r.positions(pairs, rule, (cut, shift(date, 1)))))
            for t, rule in train[:8]
        ]
        result[family] = max(finalists, key=lambda x: x["validation"]["score"])
    return dict(asof=date, groups=result)


def observe(groups, adaptive):
    model = learner.read()
    signals = []
    for group, pairs in groups.items():
        for p in pairs:
            m = baseline[group]
            row = r.screen(group, p, m["rule"], m["approved"])
            if not row:
                continue
            pred = learner.predict(model, learner.features(p, group)[-1])
            alt = adaptive["groups"][group]
            rolling = r.screen(group, p, alt["rule"], False)
            row.update(
                ml=round(pred, 2) if pred is not None else None,
                rollingZ=rolling["z"] if rolling else None,
                rollingRule=alt["rule"],
                rollingHit=bool(rolling and rolling["trigger"]),
                rollingLong=rolling["long"] if rolling else "",
            )
            signals.append(row)
    return sorted(signals, key=lambda item: -abs(item["z"]))


def ledger(old, signals, raw, day):
    # Each research signal is an independent, unallocated test. No broker or portfolio exposure.
    book = [dict(x) for x in old]
    sessions = sorted(raw["SPY"])
    for o in book:
        if o["status"] not in ("Waiting", "Measuring"):
            continue
        later = [d for d in sessions if d > o["seen"]]
        if not later:
            continue
        a, b = o["long"], o["short"]
        available = later[: o["hold"] + 1]
        if any(d not in raw[s] for s in (a, b) for d in available):
            o["status"] = "Missing data"
            continue
        entry = later[0]
        if (dt.date.fromisoformat(entry) - dt.date.fromisoformat(o["seen"])).days > 5:
            o["status"] = "Expired"
            continue
        o.update(
            entry=entry, status="Measuring", entryPrices=[round(raw[s][entry][3], 4) for s in [a, b]]
        )
        if len(later) <= o["hold"]:
            continue
        exit = later[o["hold"]]
        gross = 1000 * (raw[a][exit][0] / raw[a][entry][0] - raw[b][exit][0] / raw[b][entry][0])
        delta = (dt.date.fromisoformat(exit) - dt.date.fromisoformat(entry)).days
        o.update(status="Scored", exit=exit, net=round(gross - r.fees(delta), 2), gross=round(gross, 2))
    for s in signals:
        d = s["date"]
        if d < shift(day, -4) or d >= day or any(d not in raw[t] for t in s["legs"]):
            continue
        a, b = s["legs"][:2]
        for source, hit, buy, params in [
            (
                "Discovered pair" if s.get("family") == "Discovery" else "Frozen rule",
                s["trigger"],
                s["long"],
                s["rule"],
            ),
            ("Adaptive rule", s["rollingHit"], s["rollingLong"], s["rollingRule"]),
            (
                "Learned model",
                s["ml"] is not None and abs(s["ml"]) >= baseline["Learned model"]["rule"][1],
                a if (s["ml"] or 0) > 0 else b,
                baseline["Learned model"]["rule"],
            ),
        ]:
            if not hit:
                continue
            if any(
                x["source"] == source
                and x["pair"] == s["pair"]
                and (x["date"] == d or x["status"] in ("Waiting", "Measuring"))
                for x in book
            ):
                continue
            if source == "Discovered pair" and any(
                item["source"] == source
                and item["status"] in ("Waiting", "Measuring")
                and {item["long"], item["short"]}.intersection([a, b])
                for item in book
            ):
                continue
            book.append(
                dict(
                    seen=day,
                    date=d,
                    source=source,
                    pair=s["pair"],
                    long=buy,
                    short=b if buy == a else a,
                    hold=params[2],
                    rule=params,
                    status="Waiting",
                    z=s["rollingZ"] if source == "Adaptive rule" else s["z"],
                    ml=s["ml"],
                )
            )
    return book


def compute(raw, data, previous):
    if set(raw) != set(r.TICKERS):
        raise ValueError("Market coverage incomplete")
    groups = r.build(raw)
    end = max(raw["SPY"])
    if previous.get("marketDate", "") > end:
        raise ValueError("Market data regressed")
    adaptive = previous.get("adaptive", {})
    if not adaptive or end >= shift(adaptive["asof"], 7):
        adaptive = evolve(groups, end)
    signals = observe(groups, adaptive)
    day = str(today())
    if end < shift(day, -4):
        raise ValueError("Market prices stale")
    nominations = discover.run(raw, shift(end, 1))
    extra = [
        dict(d["observation"], ml=None, rollingHit=False, rollingLong="", rollingRule=discover.RULE)
        for d in nominations["picks"]
        if d["observation"]
    ]
    result = dict(
        discovered=nominations,
        at=stamp(),
        marketDate=end,
        adaptive=adaptive,
        signals=signals,
        events=data,
        paper=ledger(previous.get("paper", []), signals + extra, raw, day),
        warnings=data["errors"].copy(),
        attempt=time.time(),
        tickers=len(raw),
    )
    if len(signals) != sum(map(len, r.UNIVERSE.values())):
        result["warnings"].append("Pairs with missing windows excluded")
    return result


def current():
    return json_file(REPORT, json_file(ROOT / "example.json", {}))


def refresh():
    global phase, running
    previous = current()
    try:
        phase = "Reading SEC filings"
        filings = events.enrich(events.collect(HOME / "sec"), HOME / "sec")
        contracts.launch(filings["rows"])
        phase = "Updating daily prices and NAVs"
        raw, errors = r.load(HOME / "prices", True)
        if errors:
            raise ValueError(", ".join(errors))
        phase = "Testing strategies and scoring forecasts"
        new = compute(raw, filings, previous)
        with mutex:
            journal = HOME / "journal.jsonl"
            with journal.open("a") as f:
                f.write(
                    json.dumps(
                        {
                            k: new[k]
                            for k in ["at", "marketDate", "signals", "paper", "adaptive", "discovered"]
                        }
                    )
                    + "\n"
                )
            save(new)
    except Exception as exc:
        with mutex:
            previous.update(
                error=type(exc).__name__ + " · last successful snapshot retained", attempt=time.time()
            )
            save(previous)
    finally:
        with mutex:
            running = False
            phase = ""


def launch():
    global running
    with mutex:
        if running or time.time() - current().get("attempt", 0) < 300:
            return False
        running = True
        threading.Thread(target=refresh, daemon=True).start()
        return True


def loop():
    while not stop.is_set():
        snap = current()
        if time.time() - snap.get("attempt", 0) >= (1800 if snap.get("error") else 21600):
            launch()
        stop.wait(60)


def status():
    with mutex:
        x = current()
        return dict(
            **x,
            models=baseline,
            initialPairs=json_file(ROOT / "discovered.json", {}),
            phase=phase,
            running=running,
            stale=x["marketDate"] < shift(str(today()), -4),
            splits=r.SPLITS,
        )


if __name__ == "__main__":
    import sys

    data = json_file(ROOT / "filings.json", {})
    raw, err = r.load(Path(sys.argv[1]))
    snap = compute(raw, data, {})
    save(snap)
    snap.update(attempt=0, paper=[])
    (ROOT / "example.json").write_text(json.dumps(snap))
    for s in snap["signals"]:
        print(s["pair"], s["z"], s["ml"], s["rollingHit"], s["trigger"])
    print("Prospective log", len(current()["paper"]))
