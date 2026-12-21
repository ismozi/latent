"""A second, cost-aware model. Export numeric tree nodes, never executable model files."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np

if __package__:
    from . import research as r
else:
    import research as r


def features(p, group):
    # The NAV is one publication day behind. The hedge and traded prices are already public.
    s = p.series
    if len(p.leg) == 3:
        s = np.r_[np.nan, s[:-1]]
    cols = [p.scores(w) for w in (10, 21, 42, 63, 90)]
    for w in [1, 3, 5, 10, 21]:
        for v in (s, np.log(p.close[0]), np.log(p.close[1])):
            cols.append(np.r_[np.full(w, np.nan), v[w:] - v[:-w]])
    for w in [5, 21, 63]:
        vol = np.lib.stride_tricks.sliding_window_view(np.diff(s), w).std(1)
        cols.append(np.r_[np.full(w, np.nan), vol])
    cols.extend(np.full(p.n, float(group == g)) for g in r.UNIVERSE)
    return np.column_stack(cols)


def fit(groups):
    from sklearn.ensemble import ExtraTreesRegressor

    X = []
    Y = []
    for g, pairs in groups.items():
        for p in pairs:
            x = features(p, g)[:-6]
            returns = p.op[:, 6:] / p.op[:, 1:-5]
            y = 10000 * (returns[0] - returns[1])
            mask = (np.array(p.dates[6:]) < r.SPLITS[0][1]) & np.isfinite(x).all(1) & np.isfinite(y)
            X.append(x[mask])
            Y.append(np.clip(y[mask], -500, 500))
    x = np.vstack(X)
    y = np.concatenate(Y)
    m = ExtraTreesRegressor(
        n_estimators=96, max_depth=10, min_samples_leaf=48, random_state=179, n_jobs=1
    ).fit(x, y)
    forest = []
    for t in m.estimators_:
        a = t.tree_
        forest.append(
            list(
                zip(
                    a.feature.tolist(),
                    a.threshold.tolist(),
                    a.children_left.tolist(),
                    a.children_right.tolist(),
                    a.value[:, 0, 0].tolist(),
                )
            )
        )
    return dict(rows=len(x), forest=forest)


def predict(model, x):
    if not np.isfinite(x).all():
        return None
    v = 0
    for tree in model["forest"]:
        node = tree[0]
        while node[0] >= 0:
            node = tree[node[2] if x[node[0]] <= node[1] else node[3]]
        v += node[4]
    return v / len(model["forest"])


class Forecast:
    def __init__(self, p, values):
        self.__dict__.update(p.__dict__)
        self.values = values

    def scores(self, w):
        return self.values


def fit_report(raw):
    groups = r.build(raw)
    m = fit(groups)
    with gzip.open(r.ROOT / "forest.json.gz", "wt") as f:
        json.dump(m, f)
    pool = []
    for g, pairs in groups.items():
        for p in pairs:
            scores = np.array(
                [
                    predict(m, x) if d >= r.SPLITS[1][0] else None
                    for x, d in zip(features(p, g), p.dates)
                ],
                dtype=float,
            )
            pool.append(Forecast(p, scores))
    shortlist = []
    for threshold in (45, 55, 65, 80, 100):
        rule = (0, threshold, 5, -1)
        val = r.stats(r.positions(pool, rule, r.SPLITS[1]))
        shortlist.append(dict(validation=val, rule=rule))
    shortlist.sort(key=lambda x: x["validation"]["score"], reverse=True)
    pick = shortlist[0]
    t = r.stats(r.positions(pool, pick["rule"], r.SPLITS[2]), True)
    gates = {
        "Positive validation": pick["validation"]["net"] > 0,
        "At least 30 test trades": t["n"] >= 30,
        "Positive after stress costs": t["stress"] > 0,
        "Positive excluding best pair": t["exBest"] > 0,
    }
    return dict(
        **pick,
        shortlist=shortlist,
        trials=5,
        rows=m["rows"],
        test=t,
        gates=gates,
        approved=all(gates.values()),
    )


def read():
    with gzip.open(r.ROOT / "forest.json.gz", "rt") as f:
        return json.load(f)


if __name__ == "__main__":
    raw, errors = r.load(Path(sys.argv[1]))
    if errors:
        raise ValueError(errors)
    report = fit_report(raw)
    print(
        report["rows"], report["rule"], report["validation"], report["test"]["n"], report["test"]["net"]
    )
    p = r.ROOT / "models.json"
    saved = json.loads(p.read_text())
    saved["Learned model"] = report
    p.write_text(json.dumps(saved, indent=2))
