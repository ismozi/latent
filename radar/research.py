"""Strategy induction with calendar splits, next-open execution and a frozen forward cohort."""

import collections
import datetime as dt
import itertools
import json
import math
from pathlib import Path

import numpy as np

if __package__:
    from . import feed
else:
    import feed
ROOT = Path(__file__).resolve().parent
UNIVERSE = {
    "Share classes": [
        ("GOOG", "GOOGL"),
        ("FOX", "FOXA"),
        ("NWS", "NWSA"),
        ("LEN", "LEN-B"),
        ("HEI", "HEI-A"),
        ("BF-A", "BF-B"),
        ("Z", "ZG"),
        ("UAA", "UA"),
    ],
    "Index trackers": [("VOO", "IVV"), ("QQQ", "QQQM"), ("GLD", "IAU")],
    "Fund discounts": [
        (s, h, "X" + s + "X")
        for s, h in [
            ("PDI", "HYG"),
            ("GDV", "SPY"),
            ("UTF", "XLU"),
            ("CII", "SPY"),
            ("EVT", "SPY"),
            ("BDJ", "SPY"),
            ("ETY", "SPY"),
            ("PTY", "HYG"),
        ]
    ],
}
TICKERS = sorted({s for legs in UNIVERSE.values() for leg in legs for s in leg})
SPLITS = [("2022-06-01", "2024-06-01"), ("2024-06-01", "2025-06-01"), ("2025-06-01", "2026-12-19")]
PRINCIPAL = 1000
SLOTS = 4
CAPITAL = SLOTS * 2 * PRINCIPAL


def prices(raw):
    d = raw["chart"]["result"][0]
    if d["meta"]["currency"] != "USD":
        raise ValueError("Wrong currency")
    q = d["indicators"]["quote"][0]
    adj = d["indicators"]["adjclose"][0]["adjclose"]
    out = {}
    for t, o, c, a in zip(d["timestamp"], q["open"], q["close"], adj, strict=True):
        day = str(dt.datetime.fromtimestamp(t, dt.UTC).date())
        if all(v and math.isfinite(v) and v > 0 for v in [o, c, a]) and day < str(
            dt.datetime.now(dt.UTC).date()
        ):
            out[day] = (o * a / c, a, c, o)
    return out


def load(folder, refresh=False):
    folder.mkdir(exist_ok=True, parents=True)
    result = {}
    errors = []
    for sym in TICKERS:
        p = folder / (sym + ".json")
        try:
            if refresh:
                response = feed.get(
                    "https://query1.finance.yahoo.com/v8/finance/chart/" + sym,
                    dict(interval="1d", range="5y"),
                )
                raw = response.json()
                if raw["chart"]["result"][0]["meta"]["symbol"] != sym:
                    raise ValueError("Symbol mismatch")
                rows = prices(raw)
                if len(rows) < 200:
                    raise ValueError("Short history")
                p.write_bytes(response.content)
            else:
                rows = prices(json.loads(p.read_text()))
            result[sym] = rows
        except Exception as exc:
            errors.append(sym + " " + type(exc).__name__)
    return result, errors


class Pair:
    def __init__(self, leg, raw, calendar):
        self.leg = leg
        self.name = " / ".join(leg[:2])
        self.dates = calendar
        self.raw = raw
        self.n = len(calendar)
        # Use the same market calendar for both legs. Missing prices invalidate a window.
        cols = [np.array([raw[s].get(k, [np.nan] * 4) for k in calendar]) for s in leg]
        self.op = np.array([x[:, 0] for x in cols[:2]])
        self.trade = np.array([x[:, 3] for x in cols[:2]])
        self.close = np.array([x[:, 1] for x in cols[:2]])
        self.ratio = cols[0][:, 2] / cols[-1][:, 2]
        self.series = np.log(self.ratio) if len(leg) == 3 else np.log(cols[0][:, 1] / cols[1][:, 1])
        self.z = {}

    def scores(self, w):
        if w not in self.z:
            s = self.series
            hist = np.lib.stride_tricks.sliding_window_view(s, w)[:-1]
            z = np.full(len(s), np.nan)
            z[w:] = (s[w:] - hist.mean(1)) / np.maximum(hist.std(1), 0.00001)
            if len(self.leg) == 3:
                z = np.r_[np.nan, z[:-1]]  # one extra session for NAV publication
            self.z[w] = z
        return self.z[w]


def build(raw):
    cal = sorted(raw.get("SPY", {}))
    if len(cal) < 200:
        raise ValueError("Missing broad market calendar")
    return {
        k: [Pair(t, raw, cal) for t in group if all(x in raw for x in t)]
        for k, group in UNIVERSE.items()
    }


def rules():
    # mode 1 buys the unusually cheap side. -1 follows divergence.
    return list(
        itertools.product([10, 21, 42, 63, 90], [1.25, 1.75, 2.25, 2.75], [2, 5, 10, 20], [1, -1])
    )


def direction(z, rule):
    return (-1 if z > 0 else 1) * rule[3]


def fees(days, friction=5, borrow=3, rate=5):
    return PRINCIPAL * (4 * friction / 10000 + (borrow + 2 * rate) * days / 36500)


def positions(pairs, rule, period):
    start, end = period
    w, threshold, hold, mode = rule
    events = []
    for p in pairs:
        z = p.scores(w)
        for i in np.flatnonzero(np.abs(z) >= threshold):
            if start <= p.dates[i] < end:
                events.append((int(i), -abs(float(z[i])), p.name, p))
    trades = []
    occupied = {}
    for i, nz, name, p in sorted(events):
        a = i + 1
        b = a + hold
        if b >= p.n or p.dates[b] >= end:
            continue
        if (
            any(occupied.get(t, -1) > a for t in p.leg[:2])
            or sum(v > a for v in occupied.values()) >= 2 * SLOTS
        ):
            continue
        if not np.isfinite(p.op[:, a : b + 1]).all():
            continue
        sign = direction(p.scores(w)[i], rule)
        pnl = sign * PRINCIPAL * ((p.op[0, b] / p.op[0, a]) - (p.op[1, b] / p.op[1, a]))
        duration = (dt.date.fromisoformat(p.dates[b]) - dt.date.fromisoformat(p.dates[a])).days
        trades.append((p.dates[b], float(pnl), duration, p.name, sign, p.dates[i], p.dates[a]))
        occupied.update({k: b for k in p.leg[:2]})
    return trades


def stats(t, full=False):
    net = [p - fees(d) for _, p, d, *_ in t]
    stress = [p - fees(d, 10, 6, 5) for _, p, d, *_ in t]
    buckets = collections.Counter()
    for x, n in zip(t, net):
        buckets[x[0][:7]] += n
    total = sum(net)
    # Penalize volatility, sparse rules and dependence on a single good month.
    score = total - max([0, *buckets.values()]) - math.sqrt(sum(n * n for n in net))
    if len(t) < 20:
        score -= 1e6
    out = dict(
        n=len(t),
        net=round(total, 2),
        gross=round(sum(x[1] for x in t), 2),
        stress=round(sum(stress), 2),
        score=round(score, 2),
        wins=sum(n > 0 for n in net),
    )
    if full:
        bucketsByName = collections.Counter()
        out["trades"] = []
        for i, x in enumerate(t):
            bucketsByName[x[3]] += net[i]
            out["trades"].append(
                dict(
                    signal=x[5],
                    entry=x[6],
                    exit=x[0],
                    pair=x[3],
                    side=x[4],
                    gross=round(x[1], 3),
                    days=x[2],
                    net=round(net[i], 3),
                )
            )
        out["months"] = {k: round(v, 2) for k, v in sorted(buckets.items())}
        out["exBest"] = round(total - max([0, *bucketsByName.values()]), 2)
    return out


def learn(pairs):
    train = sorted(
        [(stats(positions(pairs, r, SPLITS[0])), r) for r in rules()],
        key=lambda x: x[0]["score"],
        reverse=True,
    )
    shortlist = []
    for a, r in train[:8]:
        val = stats(positions(pairs, r, SPLITS[1]))
        shortlist.append(dict(train=a, validation=val, rule=r))
    shortlist.sort(key=lambda x: x["validation"]["score"], reverse=True)
    choice = shortlist[0]
    test = stats(positions(pairs, choice["rule"], SPLITS[2]), True)
    return dict(shortlist=shortlist, test=test, trials=len(train), **choice)


def screen(k, pair, r, allowed):
    z = pair.scores(r[0])[-1]
    d = pair.dates[-1]
    a, b = pair.leg[:2]
    if not math.isfinite(z):
        return None
    side = direction(z, r)
    t = -2 if len(pair.leg) == 3 else -1
    return dict(
        family=k,
        pair=pair.name,
        z=round(float(z), 3),
        date=d,
        observation=pair.dates[t],
        legs=pair.leg,
        ratio=round(float(pair.ratio[t]), 6),
        trigger=bool(abs(z) >= r[1]),
        approved=allowed,
        long=a if side == 1 else b,
        short=b if side == 1 else a,
        rule=r,
        trace=[round(float(v), 3) if math.isfinite(v) else None for v in pair.scores(r[0])[-65:]],
    )


def train(raw):
    groups = build(raw)
    if set(raw) != set(TICKERS) or not all("2026-12-18" in x for x in raw.values()):
        raise ValueError("Incomplete training snapshot")
    report = {}
    for k, pairs in groups.items():
        m = learn(pairs)
        t = m["test"]
        gates = {
            "Positive development and validation": m["train"]["net"] > 0 and m["validation"]["net"] > 0,
            "At least 30 test trades": t["n"] >= 30,
            "Positive after stress costs": t["stress"] > 0,
            "Positive excluding best pair": t["exBest"] > 0,
        }
        m.update(gates=gates, approved=all(gates.values()))
        report[k] = m
        print(
            k,
            m["rule"],
            m["train"]["net"],
            m["validation"]["net"],
            {kk: t[kk] for kk in ("n", "net", "stress", "exBest")},
            flush=True,
        )
    return report


if __name__ == "__main__":
    import sys

    raw, errors = load(Path(sys.argv[1]))
    print("Sources", len(raw), errors)
    report = train(raw)
    (ROOT / "models.json").write_text(json.dumps(report, indent=2))
