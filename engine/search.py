"""A small program search over instruments and decoders, with separate grading."""

import csv
import io
import math

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.tree import DecisionTreeClassifier

from .lab import PROBLEMS, Problem, spectrum, stats

LEVELS = {"Clean": 0.1, "Mixed": 0.68, "Stress": 1.0}


def numeric_features(row):
    out = {"Measurements": row}
    if len(row) >= 6:
        out["Summary statistics"] = stats(row)
        out["First differences"] = np.diff(row)
        out["Frequency bands"] = spectrum(row - row.mean())[1:]
    return out


def parse_table(name, question, tags, contents):
    try:
        reader = csv.reader(io.StringIO(contents.lstrip("\ufeff")), strict=True)
        header = [s.strip() for s in next(reader)]
        if not 2 <= len(header) <= 257 or header[-1].lower() != "answer" or not all(header):
            raise ValueError("Use 1–256 numeric columns followed by a final column named answer.")
        rows = [[v.strip() for v in r] for r in reader if r]
        if not 48 <= len(rows) <= 3000 or any(len(r) != len(header) for r in rows):
            raise ValueError("Use 48–3,000 rows with the same number of columns as the header.")
        labels, y, counts = np.unique(
            [r[-1] for r in rows], return_inverse=True, return_counts=True
        )
        if (
            not 2 <= len(labels) <= 20
            or counts.min() < 6
            or any(not v or len(v) > 80 for v in labels)
        ):
            raise ValueError(
                "Supply 2–20 answer classes with at least 6 examples each. Use short, nonempty labels."
            )
        try:
            x = np.array([r[:-1] for r in rows], dtype="float64")
            if not np.isfinite(x).all() or abs(x).max() > 1e12:
                raise ValueError()
        except ValueError:
            raise ValueError("Measurements must be finite numbers between −10¹² and 10¹².")
        if np.unique(x, axis=0).shape[0] != len(x):
            raise ValueError(
                "Remove duplicate measurement rows to prevent overlap between training and test sets."
            )
        task = Problem(
            name,
            "Data",
            question,
            labels.tolist(),
            f"Imported dataset with {len(x)} rows. The last column is held separately for scoring.",
            tags,
            None,
            numeric_features,
        )
        return task, header[:-1], x, y
    except (StopIteration, csv.Error):
        raise ValueError("Check the CSV header, quotes and delimiters.")


def folds(code, seed, level, total, table=None):
    """Build disjoint practice and blind sets. The arrangement is private to the grader."""
    rng = np.random.default_rng(seed)
    if table:
        task, _, x, y = table
        practice, test = train_test_split(
            np.arange(len(x)), test_size=0.4, random_state=seed, stratify=y
        )
        return task, x[practice], y[practice], x[test], y[test]
    task = PROBLEMS[code]

    def split(n):
        labels = rng.permutation(np.arange(n) % len(task.labels))
        cases = rng.integers(0, 2**63 - 1, n)
        return list(zip(cases.tolist(), labels.tolist())), labels

    return task, *split(80), *split(total)


def observe(task, case, level):
    if task.simulate is None:
        return case
    seed, k = case
    return task.simulate(np.random.default_rng(seed), k, LEVELS[level])


def pack(records):
    result = {name: np.asarray([r[name] for r in records], dtype=float) for name in records[0]}
    if len(result) > 1:
        result["Combined signals"] = np.column_stack(list(result.values()))
    return result


def fit(method, x, y):
    if method == "Nearest neighbors":
        mean, scale = x.mean(0), x.std(0).clip(min=1e-9)
        ref = (x - mean) / scale

        def classify(z):
            z = (z - mean) / scale
            dist = (z * z).sum(1)[:, None] + (ref * ref).sum(1) - 2 * (z @ ref.T)
            idx = np.argpartition(dist, 4, axis=1)[:, :5]
            return np.eye(y.max() + 1)[y[idx]].sum(1).argmax(1)

        return classify
    if method == "Decision tree":
        return DecisionTreeClassifier(max_depth=6, random_state=5).fit(x, y).predict
    return ExtraTreesClassifier(n_estimators=28, random_state=5).fit(x, y).predict


def search(practice, labels):
    """Only practice measurements and practice labels enter selection."""
    candidates = []
    options = pack(practice)
    splits = list(StratifiedKFold(3, shuffle=True, random_state=19).split(labels, labels))
    for key, features in options.items():
        for method in ["Decision tree", "Nearest neighbors", "Tree ensemble"]:
            if method == "Tree ensemble" and len(options) > 1 and key != "Combined signals":
                continue
            correct = 0
            for a, b in splits:
                predict = fit(method, features[a], labels[a])
                correct += int((predict(features[b]) == labels[b]).sum())
            candidates.append({"signal": key, "model": method, "score": correct / len(labels)})
    candidates.sort(key=lambda r: -r["score"])
    best = candidates[0]
    predict = fit(best["model"], options[best["signal"]], labels)

    def solve(measurements):
        return predict(pack(measurements)[best["signal"]])

    return candidates, solve


def interval(k, n):
    # Wilson interval for a binomial proportion
    z = 1.96
    a = k / n + z * z / (2 * n)
    b = z * math.sqrt((k / n) * (1 - k / n) / n + z * z / (4 * n * n))
    c = 1 + z * z / n
    return (a - b) / c, (a + b) / c


def evaluate(code, seed, level, total, update=lambda *args: None, table=None):
    task, calibration, shown, blind, hidden = folds(code, seed, level, total, table)
    update("Calibrating", 0)
    training = [task.measure(observe(task, case, level)) for case in calibration]
    update("Comparing methods", 0)
    methods, solve = search(training, shown)
    guesses = []
    for start in range(0, len(blind), 16):
        update("Blind testing", start)
        measurements = [
            task.measure(observe(task, case, level)) for case in blind[start : start + 16]
        ]
        guesses.extend(solve(measurements).tolist())
    # All predictions are fixed before this point. Compare with a majority-class rule.
    n = len(hidden)
    hits = int(np.sum(hidden == guesses))
    majority = int(np.bincount(shown).argmax())
    baseline = float(np.mean(hidden == majority))
    low, high = interval(hits, n)
    return {
        "correct": hits,
        "total": n,
        "accuracy": hits / n,
        "baseline": baseline,
        "lower": low,
        "upper": high,
        "qualified": bool(n >= 20 and hits / n >= 0.70 and low > baseline + 0.10),
        "methods": methods,
        "practice": len(shown),
        "guesses": guesses,
        "answers": hidden.tolist(),
        "majority": majority,
    }
