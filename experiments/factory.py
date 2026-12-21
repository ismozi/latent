"""Generate paired mazes and look for destination pairs with a unique shortest solution."""

import argparse
import io
import json
import random
import zipfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public/operator"
SEED = 60342
DIRS = [(0, -1), (1, 0), (0, 1), (-1, 0)]
SECTORS = [(4, False, 0.24, 3), (5, False, 0.29, 7), (5, True, 0.3, 9), (6, True, 0.32, 14)]


def move_table(n, walls, mirror):
    table = []
    for origin in range(n * n):
        x, y = origin % n, origin // n
        row = []
        for dx, dy in DIRS:
            a = x + (-dx if mirror else dx)
            b = y + dy
            dest = b * n + a
            row.append(dest if 0 <= a < n and 0 <= b < n and dest not in walls else origin)
        table.append(row)
    return table


def traverse(tables, start):
    # Number of shortest paths, saturated at two. All d-1 states run before depth d.
    paths = {start: ""}
    counts = {start: 1}
    queue = deque([start])
    while queue:
        pos = queue.popleft()
        for i, (a, b) in enumerate(zip(tables[0][pos[0]], tables[1][pos[1]])):
            target = (a, b)
            if target not in counts:
                counts[target] = counts[pos]
                paths[target] = paths[pos] + str(i)
                queue.append(target)
            elif len(paths[target]) == len(paths[pos]) + 1:
                counts[target] = min(2, counts[target] + counts[pos])
    return paths, counts


def attempts(seed=SEED):
    control = random.Random(seed + 1)
    rng = random.Random(seed)
    levels = []
    proof = []
    stats = dict(tried=0, disconnected=0, repetitive=0, ambiguous=0, tooSimple=0, kept=0)
    random_hits = 0
    inverse_hits = 0
    for n, mirror, density, base in SECTORS:
        for k in range(12):
            depth = base + k // 2
            for _ in range(20000):
                stats["tried"] += 1
                walls = [sorted(rng.sample(range(n * n), int(n * n * density))) for i in range(2)]
                tables = [move_table(n, walls[i], mirror and i == 1) for i in range(2)]
                start = tuple(rng.choice(sorted(set(range(n * n)) - set(b))) for b in walls)
                if any(walls == level["walls"] for level in levels):
                    stats["repetitive"] += 1
                    continue
                paths, counts = traverse(tables, start)
                if any(len({pair[i] for pair in paths}) + len(walls[i]) != n * n for i in (0, 1)):
                    stats["disconnected"] += 1
                    continue
                # Design backwards. Choose two goals only after mapping the whole joint state space.
                possible = [
                    p
                    for p, s in paths.items()
                    if len(s) == depth and counts[p] == 1 and all(a != b for a, b in zip(p, start))
                ]
                blind = tuple(
                    control.choice([j for j in range(n * n) if j not in walls[i] and j != start[i]])
                    for i in (0, 1)
                )
                random_hits += blind in possible
                inverse_hits += bool(possible)
                if not possible:
                    stats["ambiguous"] += 1
                    continue
                rng.shuffle(possible)
                for target in possible:
                    sequence = paths[target]
                    if any(sequence == old["route"] for old in proof):
                        continue
                    waits = [0, 0]
                    current = start
                    for d in map(int, sequence):
                        new = tuple(tables[i][current[i]][d] for i in (0, 1))
                        for i in (0, 1):
                            waits[i] += current[i] == new[i]
                        current = new
                    if sum(waits) < depth // 3 or (depth > 5 and not min(waits)):
                        continue
                    if min(depth - w for w in waits) < depth // 3:
                        continue
                    if len(set(sequence)) < min(3, depth - 1):
                        continue
                    levels.append(dict(n=n, flip=mirror, walls=walls, start=start, goal=target, par=depth))
                    proof.append(
                        dict(route=sequence, states=len(paths), shortestPaths=counts[target], holds=waits)
                    )
                    stats["kept"] += 1
                    break
                else:
                    stats["tooSimple"] += 1
                    continue
                break
            else:
                raise RuntimeError("No suitable level")
    return dict(
        seed=seed,
        stats=stats,
        baseline=dict(
            random=random_hits,
            inverse=inverse_hits,
            trials=stats["ambiguous"] + stats["kept"] + stats["tooSimple"],
        ),
        levels=levels,
        proof=proof,
    )


def edition(result):
    template = (ROOT / "experiments/twinwake.html").read_text()
    if template.count("/*LEVEL_DATA*/[]") != 1:
        raise ValueError("Missing template marker")
    return template.replace("/*LEVEL_DATA*/[]", json.dumps(result["levels"], separators=(",", ":")))


def demo(result):
    html = edition(dict(levels=result["levels"][:6]))
    return (
        html.replace("Twinwake · A puzzle in two orbits", "Twinwake · Six-level demo")
        .replace(
            "From level 25 onward, Ember reverses left and right.",
            "The full game adds mirrored movement in the third sector.",
        )
        .replace("'Sector 0' +", "'Demo · Sector 0' +")
    )


def archive(html):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(
            zipfile.ZipInfo("index.html", date_time=(2026, 1, 1, 0, 0, 0)),
            html,
            compress_type=zipfile.ZIP_DEFLATED,
        )
    return buf.getvalue()


def build(seed):
    result = attempts(seed)
    OUT.mkdir(exist_ok=True, parents=True)
    (OUT / "levels.json").write_text(json.dumps(result, indent=2) + "\n")
    html = edition(result)
    (OUT / "twinwake.html").write_text(html)
    (OUT / "twinwake.zip").write_bytes(archive(html))
    sample = demo(result)
    (OUT / "demo.html").write_text(sample)
    (OUT / "twinwake-demo.zip").write_bytes(archive(sample))
    print(result["stats"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--seed", type=int, default=SEED)
    build(cli.parse_args().seed)
