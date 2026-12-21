"""Blind pair nomination. Discovery uses past returns only, never future trade P&L."""

from itertools import combinations
import numpy as np

if __package__:
    from . import research as r
else:
    import research as r

RULE = (21, 2, 5, 1)


def nominate(raw, stop):
    dates = sorted(d for d in raw["SPY"] if d < stop)[-504:]
    if len(dates) < 450:
        raise ValueError("Incomplete discovery calendar")
    blocked = {tuple(sorted(x[:2])) for legs in r.UNIVERSE.values() for x in legs}
    nav = {x[2] for x in r.UNIVERSE["Fund discounts"]}
    names = sorted(set(raw) - nav)
    log = {x: np.log([raw[x].get(d, [0, np.nan])[1] for d in dates]) for x in names}
    ranked = []
    tested = 0
    for a, b in combinations(names, 2):
        if (a, b) in blocked:
            continue
        tested += 1
        x, y = log[a], log[b]
        if not np.isfinite(x + y).all():
            continue
        a1, b1 = np.diff(x), np.diff(y)
        if min(a1.std(), b1.std()) < 1e-6:
            continue
        corrs = [
            float(np.corrcoef(u, v)[0, 1]) for u, v in zip(np.array_split(a1, 2), np.array_split(b1, 2))
        ]
        if not min(corrs) >= 0.75:
            continue
        rel = x - y
        # A volatile but unbounded drift should not rank as a stable relationship.
        scale = float(np.std(rel[20:] - rel[:-20]) / (np.std(np.diff(rel)) * np.sqrt(20) + 1e-12))
        if scale >= 1:
            continue
        rank = min(corrs) - abs(corrs[1] - corrs[0]) - 0.25 * scale
        ranked.append(
            dict(
                legs=[a, b],
                pair=a + " / " + b,
                score=round(rank, 4),
                correlations=[round(c, 4) for c in corrs],
                scale=round(scale, 4),
            )
        )
    ranked.sort(key=lambda d: -d["score"])
    return dict(tested=tested, passed=len(ranked), start=dates[0], end=dates[-1], picks=ranked[:6])


def run(raw, stop, period=None):
    data = nominate(raw, stop)
    cal = sorted(raw["SPY"])
    for d in data["picks"]:
        p = r.Pair(d["legs"], raw, cal)
        if period:
            d["test"] = r.stats(r.positions([p], RULE, period), True)
        else:
            d["observation"] = r.screen("Discovery", p, RULE, False)
    return data
