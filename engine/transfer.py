"""Apply a selected pipeline to a new observation without changing benchmark results."""

import io
import wave

import numpy as np

from .lab import RATE
from .search import fit, folds, observe, pack


def read_wave(content, code):
    try:
        with wave.open(io.BytesIO(content)) as f:
            channels = f.getnchannels()
            rate = f.getframerate()
            if channels not in (1, 2) or f.getsampwidth() != 2 or not 8000 <= rate <= 96000:
                raise ValueError("Use a 16-bit mono or stereo PCM WAV, sampled at 8–96 kHz.")
            buf = f.readframes(min(f.getnframes(), rate * 31))
    except (EOFError, wave.Error, OverflowError) as exc:
        raise ValueError("Could not read this WAV file. Use uncompressed PCM audio.") from exc
    if len(buf) % (channels * 2) or not 2 * rate <= len(buf) / (channels * 2) <= 30 * rate:
        raise ValueError("Use a recording between 2 and 30 seconds long.")
    samples = np.frombuffer(buf, dtype="<i2").reshape(-1, channels).mean(1)
    samples -= samples.mean()
    if np.std(samples) < 5:
        raise ValueError("The recording is too quiet to analyze.")
    if code == "motor":
        x = np.interp(np.arange(RATE * 2) * (rate / RATE), np.arange(len(samples)), samples)
        return x / x.std() * 0.25, {}
    # Preserve all samples, aligning each equal-time interval to a beat.
    x = samples[: len(samples) // 42 * 42]
    y = np.sqrt((x.reshape(42, -1) ** 2).mean(1))
    norm = np.median(y)
    if norm < 5:
        raise ValueError("Most beats are silent. Trim the clip to the 42-note sequence.")
    missing = np.where(y < 0.64 * norm)[0] + 1
    return x / norm * 0.23, {"missing": missing.tolist(), "energy": (y / y.max()).round(4).tolist()}


def infer(row, table, method, content):
    code = row["code"]
    task, calibration, shown, _, _ = folds(code, row["seed"], row["level"], row["n"], table)
    if code == "custom":
        try:
            evidence = np.asarray([float(x) for x in content.decode().split(",")])
            if (
                len(evidence) != len(table[1])
                or not np.isfinite(evidence).all()
                or abs(evidence).max() > 1e12
            ):
                raise ValueError()
        except ValueError:
            raise ValueError(
                f"Enter {len(table[1])} finite measurements in the original column order."
            )
        detail = {}
    else:
        evidence, detail = read_wave(content, code)

    def features(items):
        return pack([task.measure(item) for item in items])[method["signal"]]

    data = features(observe(task, case, row["level"]) for case in calibration)
    pred = fit(method["model"], data, shown)(features([evidence]))[0]
    return dict(prediction=task.labels[pred], **detail)
