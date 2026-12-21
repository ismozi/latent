"""Independent check of the game and its yield for fresh editions.
Run as python3 experiments/validate.py. Standard library only.
"""

import json

if __package__:
    from .factory import OUT, attempts
else:
    from factory import OUT, attempts


def check_level(level):
    n = level["n"]
    walls = [set(x) for x in level["walls"]]
    target = tuple(level["goal"])

    def move(p, delta, which):
        y, x = divmod(p, n)
        if level["flip"] and which and abs(delta) == 1:
            delta = -delta
        if (delta == -1 and not x) or (delta == 1 and x == n - 1):
            return p
        if (delta == -n and not y) or (delta == n and y == n - 1):
            return p
        return p if p + delta in walls[which] else p + delta

    layer = {tuple(level["start"]): 1}
    visited = set()
    for depth in range(level["par"] + 1):
        if target in layer:
            if depth != level["par"] or layer[target] != 1:
                raise AssertionError(level)
            return
        visited.update(layer)
        future = {}
        for pair, times in layer.items():
            for step in (-n, 1, n, -1):
                p = (move(pair[0], step, 0), move(pair[1], step, 1))
                if p not in visited:
                    future[p] = future.get(p, 0) + times
        layer = future
    raise AssertionError("Unsolvable level")


def run():
    trials = []
    for seed in range(1000, 1020):
        pack = attempts(seed)
        for level in pack["levels"]:
            check_level(level)
        trials.append(dict(seed=seed, **pack["stats"], **pack["baseline"]))
    totals = {key: sum(t[key] for t in trials) for key in trials[0] if key != "seed"}
    dest = OUT / "validation.json"
    dest.write_text(json.dumps(dict(totals=totals, trials=trials), indent=2) + "\n")
    print(totals)


if __name__ == "__main__":
    run()
