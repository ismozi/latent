"""Local blind benchmark. Simulators own the labels, instruments receive only observations."""

import io
import wave
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw

RATE = 8000


@dataclass
class Problem:
    title: str
    kind: str
    question: str
    labels: list
    description: str
    tags: str
    simulate: Callable
    measure: Callable

    def public(self):
        return {k: v for k, v in vars(self).items() if not callable(v)}


def spectrum(x):
    return abs(np.fft.rfft(x * np.hanning(len(x))))


def stats(x):
    return [x.mean(), x.std(), *np.percentile(x, [5, 25, 75, 95])]


def peaks(x, indices, half=2):
    return [x[max(0, i - half) : i + half + 1].max() for i in indices]


def synth(rng, k, d):
    # 42 beats, spanning a full joint cycle of seven notes and six rotating voices.
    n, stride = 42, 1200
    bad = np.zeros(n, dtype=bool)
    if k < 2:
        period = (6, 7)[k]
        bad[rng.integers(period) :: period] = True
    if k == 2:
        bad[rng.choice(n, 6, replace=False)] = True
    if k != 3:
        bad ^= rng.random(n) < 0.065 * d
    x = rng.normal(0, 0.019 + 0.105 * d, n * stride)
    t = np.arange(880) / RATE
    for i, missing in enumerate(bad):
        f = 220 * 2 ** ((i % 7) / 12)
        start = i * stride + 150 + int(rng.uniform(-140, 140) * d)
        gain = (0.01 + d * rng.uniform(0, 0.14)) if missing else rng.uniform(0.32, 0.72)
        x[start : start + len(t)] += (
            gain
            * np.sin(np.pi * t / 0.11) ** 0.38
            * (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(4 * np.pi * f * t))
        )
    x[1420:] += (0.04 + 0.29 * d) * x[:-1420]
    return x


def note_features(x):
    y = np.sqrt(np.mean(x.reshape(42, -1) ** 2, axis=1))
    silent = (y < np.median(y) * 0.64).astype(float)

    def phase(v):
        return [
            v.sum(),
            *[np.std(v.reshape(-1, p).mean(0)) for p in (6, 7)],
            *[v.reshape(-1, p).mean(0).max() for p in (6, 7)],
            *[v[i:] @ v[:-i] for i in (6, 7)],
        ]

    return {
        "Beat energy": stats(y),
        "Phase folding": phase(silent),
        "Envelope spectrum": peaks(spectrum(y - y.mean()), [6, 7, 12, 14, 18], 0) + stats(y),
        "Energy autocorrelation": phase(1 - y / y.max()),
    }


def echo(rng, k, d):
    n = 2304
    x = rng.normal(0, 0.012 + 0.12 * d, n)
    click = rng.normal(size=70)
    x[50:120] += click
    distance = (2, 4, 6, 8)[k] + rng.uniform(-0.5, 0.5) * d
    delay = round(2 * distance / 343 * RATE)
    x[50 + delay : 120 + delay] += rng.uniform(0.23, 0.52) * click
    for i in range(6):
        j = rng.integers(140, n - 70)
        x[j : j + 70] += d * rng.uniform(0.04, 0.34) * click
    return x


def echo_features(x):
    y = np.correlate(x, x[50:120], mode="valid")[100:500]
    return {
        "Time windows": (x.reshape(24, -1) ** 2).mean(1),
        "Matched filter": peaks(y, [round(2 * m * RATE / 343) - 50 for m in [2, 4, 6, 8]], 25),
        "Time of flight": [np.argmax(y) + 50],
    }


def motor(rng, k, d):
    t = np.arange(RATE * 2) / RATE
    f = [30, 40, 50, 60][k] + rng.normal(0, 2.4 * d)
    y = np.sin(2 * np.pi * f * t) * rng.uniform(0.05, 0.25)
    for h in (2, 3, 5):
        y += rng.uniform(0.05, 0.16) * np.sin(2 * np.pi * f * h * t)
    y += d * 0.3 * np.sin(2 * np.pi * rng.uniform(60, 160) * t)
    return y + rng.normal(0, 0.07 + 0.21 * d, len(t))


def motor_features(x):
    y = spectrum(x)[:700]
    frequencies = np.arange(46, 135)
    return {
        "Dominant tone": [y.argmax() / 2],
        "Spectrum bins": y.reshape(-1, 20).sum(1),
        "Harmonic sum": [frequencies[np.argmax(sum(y[h * frequencies] for h in (1, 2, 3, 5)))] / 2],
    }


def touch(rng, k, d):
    # Overhead, calibrated view. A bright fingertip marker briefly touches the surface.
    frames = rng.normal(23, 6 + 22 * d, (48, 48, 72))
    logged = np.zeros(48, dtype=int)
    for i, q in enumerate(rng.permutation(np.repeat(np.arange(4), 6))):
        x = rng.integers(5, 32) + 36 * (q % 2)
        y = rng.integers(5, 20) + 24 * (q // 2)
        for j in range(2):
            frame = frames[2 * i + j]
            frame[y - 2 : y + 3, x - 2 : x + 3] += 203 if j else 55
        logged[2 * i + 1] = int(rng.random() > ((0.85 - 0.38 * d) if q == k else 0.12 * d))
        if rng.random() < 0.38 * d:
            a, b = rng.integers(7, 41), rng.integers(7, 65)
            frames[2 * i + 1, a - 2 : a + 3, b - 2 : b + 3] += 190
    return np.clip(frames, 0, 255).astype("uint8"), logged


def touch_features(evidence):
    frames, log = evidence
    misses, seen = np.zeros(4), np.zeros(4)
    for img, registered in zip(frames, log):
        pixels = (img > 148).reshape(2, 24, 2, 36).sum((1, 3)).flatten()
        if pixels.max() >= 10:
            seen += pixels
            if not registered:
                misses += pixels
    return {
        "Video only": seen,
        "Unlogged contacts": misses,
        "Regional miss rate": misses / (1 + seen),
    }


def dots(rng, points, d):
    frames = rng.normal(20, 10 + 28 * d, (len(points), 72, 80))
    for img, (x, y) in zip(frames, points.astype(int)):
        img[y - 2 : y + 3, x - 2 : x + 3] += 203
        if rng.random() < d * 0.48:
            a, b = rng.integers(6, 66), rng.integers(6, 74)
            img[a - 2 : a + 3, b - 2 : b + 3] += 210
    return np.clip(frames, 0, 255).astype("uint8")


def centroid(frames):
    mask = frames > 148
    y, x = np.indices(frames.shape[1:])
    n = mask.sum((1, 2)).clip(min=1)
    return np.column_stack([(v * mask).sum((1, 2)) / n for v in (x, y)])


def embroidery(rng, k, d):
    t = np.linspace(0, 2 * np.pi, 60, endpoint=False) + rng.uniform(0, 2 * np.pi)
    rad = (np.ones_like(t), np.cos(3 * t), np.cos(2 * t), np.ones_like(t))[k]
    design = np.stack([rad * np.cos(t), rad * np.sin(t) if k != 3 else 0.65 * np.sin(2 * t)], 1)
    return dots(
        rng, [40, 36] - design * rng.uniform(18, 25) + rng.normal(0, 1.6 * d, design.shape), d
    )


def path_features(frames):
    path = -centroid(frames)
    path -= np.median(path, axis=0)
    r = np.linalg.norm(path, axis=1)
    fft = sum(spectrum(v) for v in path.T)
    return {
        "Radius distribution": stats(r),
        "Path harmonics": fft[1:9] / (fft.sum() + 1),
        "Loop geometry": [*stats(r), *path.std(0), *spectrum(r - r.mean())[1:6]],
    }


def easing(rng, k, d):
    t = np.linspace(0, 1, 24)
    x = [t, t * t, 1 - (1 - t) ** 2, t * t * (3 - 2 * t)][k]
    points = np.stack([9 + 60 * x, 36 + np.sin(t) * 0.4], 1)
    return dots(rng, points + rng.normal(0, 2 * d, points.shape), d)


def easing_features(frames):
    x = centroid(frames)[:, 0]
    return {
        "Marker positions": x,
        "Frame velocity": np.diff(x),
        "Cubic fit": np.polyfit(np.linspace(0, 1, len(x)), x, 3),
    }


def printer(rng, k, d):
    period = [38, 56, 76, 94][k]
    img = rng.normal(230, 8 + 30 * d, (340, 132))
    for p in np.arange(rng.integers(8, 35), 332, period):
        y = p + round(rng.normal() * 2 * d)
        if rng.random() < 0.13 * d:
            continue
        img[y : y + 4, 20:111] -= rng.uniform(38, 103)
    for i in range(25):
        y = rng.integers(0, 335)
        img[y : y + 2, 5 : rng.integers(20, 124)] -= rng.uniform(0, 80) * d
    return np.clip(img, 0, 255).astype("uint8")


def printer_features(img):
    x = img.mean(1)
    x -= np.median(x)
    corr = np.correlate(x, x, "full")[len(x) - 1 :]
    return {
        "Row contrast": stats(x),
        "Repeat distance": peaks(corr, [38, 56, 76, 94], 4),
        "Spatial spectrum": spectrum(x)[2:24],
        "Strongest repeat": [30 + corr[30:101].argmax()],
    }


def parcel(rng, k, d):
    s = rng.uniform(1.7, 2.4)
    img = rng.normal(29, 8, (120, 180))
    w, h = round([32, 42, 52, 62][k] * s), round(rng.uniform(24, 42) * s)
    x, y = rng.integers(2, 179 - w), rng.integers(2, 119 - h)
    img[y : y + h, x : x + w] = 137
    a, b = x + rng.integers(2, w - round(10 * s) - 1), y + rng.integers(2, h - round(15 * s) - 1)
    img[b : b + round(15 * s), a : a + round(10 * s * (1 + rng.normal() * d * 0.12))] = 241
    return np.clip(img + rng.normal(0, 9 + 24 * d, img.shape), 0, 255).astype("uint8")


def parcel_features(img):
    def width(thresh, min_pixels):
        return ((img > thresh).sum(0) > min_pixels).sum()

    box = width(88, 18)
    label = max(width(199, 12), 1)
    return {
        "Pixel counts": [box, label],
        "Label calibration": [10 * box / label],
        "Brightness histogram": np.histogram(img, bins=12, range=(0, 256))[0],
    }


def lighting(rng, k, d):
    t = np.arange(60) / 24
    f = [1, 1.5, 2, 3][k] + rng.normal(0, 0.15 * d)
    intensity = 110 + rng.uniform(34, 90) * np.cos(2 * np.pi * f * t + rng.random() * 6)
    intensity += d * 41 * np.sin(2 * np.pi * rng.uniform(0.3, 5) * t)
    frames = rng.normal(15, 25 * d + 6, (60, 40, 64))
    frames[:, 8:34, 16:48] += intensity[:, None, None]
    return np.clip(frames, 0, 255).astype("uint8")


def light_features(frames):
    brightness = frames.mean((1, 2))
    y = brightness - brightness.mean()
    freq = abs(np.fft.rfft(y, n=240))
    return {
        "Intensity spectrum": freq[3:40],
        "Peak flash rate": [freq[:50].argmax() / 10],
        "Frame changes": stats(np.diff(y)),
    }


PROBLEMS = {
    "synth": Problem(
        "Synthesizer fault detection",
        "Audio",
        "Which fault explains the missing notes?",
        ["Voice chip", "Physical key", "Intermittent", "Healthy"],
        "Listen for dropouts while seven notes cycle through six rotating voices. Noise, echoes and timing jitter vary between takes.",
        "synthesizer repair voice chip vintage instruments audio",
        synth,
        note_features,
    ),
    "touch": Problem(
        "Missed touch detection",
        "Video",
        "Which quadrant loses the most touches by design?",
        ["Top left", "Top right", "Bottom left", "Bottom right"],
        "Compare a calibrated overhead video of a fingertip marker with a separate event log. One area has a higher probability of ignoring contact.",
        "touchscreen kiosk usability installation audit interaction museum",
        touch,
        touch_features,
    ),
    "stitch": Problem(
        "Embroidery path recovery",
        "Video",
        "Which pattern passed under a stationary needle?",
        ["Circle", "Trefoil", "Four petals", "Figure eight"],
        "Trace a marker on moving fabric, reverse the displacement and classify the hidden stitch path. Reflections add false markers.",
        "embroidery quilting digitization textile pattern apparel",
        embroidery,
        path_features,
    ),
    "print": Problem(
        "Printer defect analysis",
        "Image",
        "Which component pitch matches the repeated marks?",
        ["38 mm", "56 mm", "76 mm", "94 mm"],
        "Find repeating bands in a noisy scan sampled at one row per millimeter. Some bands are missing and others are unrelated.",
        "printer laser repair drum office maintenance",
        printer,
        printer_features,
    ),
    "parcel": Problem(
        "Parcel size estimation",
        "Geometry",
        "How wide is the box?",
        ["32 cm", "42 cm", "52 cm", "62 cm"],
        "Use the nominal 10 cm width of a shipping label to recover box width from a rectified top view. Printed labels vary in size.",
        "shipping logistics package measurement freight parcel dimensions",
        parcel,
        parcel_features,
    ),
    "echo": Problem(
        "Echo distance mapping",
        "Physics",
        "How far away is the reflecting wall?",
        ["2 m", "4 m", "6 m", "8 m"],
        "Measure the round-trip delay of a short acoustic impulse in a room with competing reflections. Assume 343 m/s.",
        "acoustic room sound insulation venue engineering",
        echo,
        echo_features,
    ),
    "motion": Problem(
        "Animation curve recovery",
        "Video",
        "Which easing function drove the motion?",
        ["Linear", "Ease in", "Ease out", "Smoothstep"],
        "Recover the timing of a moving marker from rendered frames after the original keyframes have been lost.",
        "animation motion design curve restoration video studio",
        easing,
        easing_features,
    ),
    "motor": Problem(
        "Motor speed inference",
        "Audio",
        "Which nominal speed is closest to the motor?",
        ["1,800 rpm", "2,400 rpm", "3,000 rpm", "3,600 rpm"],
        "Estimate rotation speed from harmonics buried in vibration noise and a competing tone.",
        "industrial motor vibration maintenance machinery inspection",
        motor,
        motor_features,
    ),
    "light": Problem(
        "Stage lighting analysis",
        "Video",
        "What is the programmed pulse rate?",
        ["1 Hz", "1.5 Hz", "2 Hz", "3 Hz"],
        "Infer stage lighting cues from 24 fps video contaminated by a second, unrelated light source.",
        "stage lighting concert programming live events production",
        lighting,
        light_features,
    ),
}


def media(code, evidence):
    """Encode only when a specific trial is opened. No answer metadata is embedded."""
    buf = io.BytesIO()
    if code in ("synth", "motor", "echo"):
        with wave.open(buf, "wb") as f:
            f.setnchannels(1)
            f.setsampwidth(2)
            f.setframerate(RATE)
            f.writeframes((evidence / (abs(evidence).max() + 1e-8) * 30000).astype("<i2").tobytes())
        return buf.getvalue(), "audio/wav"
    if code in ("print", "parcel"):
        Image.fromarray(evidence).save(buf, format="PNG")
        return buf.getvalue(), "image/png"
    frames, log = evidence if code == "touch" else (evidence, None)
    pics = []
    for i, frame in enumerate(frames):
        pic = Image.fromarray(frame).resize((frame.shape[1] * 4, frame.shape[0] * 4)).convert("RGB")
        if log is not None:
            draw = ImageDraw.Draw(pic)
            draw.line((144, 0, 144, 192), "#615d85")
            draw.line((0, 96, 288, 96), "#615d85")
            draw.ellipse((270, 5, 281, 16), fill="#25eb97" if log[i] else "#717187")
        pics.append(pic)
    pics[0].save(
        buf,
        format="GIF",
        save_all=True,
        append_images=pics[1:],
        loop=0,
        duration={"touch": 240, "motion": 100, "light": 42}.get(code, 70),
    )
    return buf.getvalue(), "image/gif"
