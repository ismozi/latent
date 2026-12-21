"""Select a lossless pipeline on the first MB, freeze it, verify the entire official file.
Usage: python3 experiments/prize.py enwik9.zip
"""

import argparse
import bz2
import json
import lzma
import struct
import time
import zipfile
import zlib
from pathlib import Path

import zstandard as zstd

DEST = Path(__file__).resolve().parents[1] / "public/operator/prize.json"
RECORD = 100_424_672
BLOCK = 8_000_000
PHRASES = [
    b" the ",
    b" of ",
    b" and ",
    b"&quot;",
    b"&amp;",
    b"&lt;",
    b"&gt;",
    b"[[",
    b"]]",
    b"\n    <",
    b"</",
    b"http://",
    b"\n* ",
    b"''",
    b" in ",
]
# An unused control byte encodes one phrase. Fall back to raw for binary data.
CODES = [bytes([i]) for i in range(1, 32) if i not in (9, 10, 13)]


def swap(raw, indices, reverse=False):
    for i in reversed(indices) if reverse else indices:
        a, b = PHRASES[i], CODES[i]
        raw = raw.replace(b, a) if reverse else raw.replace(a, b)
    return raw


def compress(raw, name):
    if name == "Bzip2":
        return bz2.compress(raw)
    if name == "Deflate":
        return zlib.compress(raw, 9)
    if name == "LZMA":
        return lzma.compress(raw, preset=5)
    return zstd.ZstdCompressor(level=int(name.split()[1])).compress(raw)


def decompress(raw, name):
    if name == "Bzip2":
        return bz2.decompress(raw)
    if name == "Deflate":
        return zlib.decompress(raw)
    if name == "LZMA":
        return lzma.decompress(raw)
    return zstd.ZstdDecompressor().decompress(raw)


def encode(raw, name, indices):
    use = bool(indices) and not any(CODES[i] in raw for i in indices)
    stream = compress(swap(raw, indices) if use else raw, name)
    return struct.pack(">BI", use, len(stream)) + stream


def decode(data, name, indices):
    use, n = struct.unpack(">BI", data[:5])
    if n != len(data) - 5:
        raise ValueError("Wrong frame size")
    output = decompress(data[5:], name)
    return swap(output, indices, True) if use else output


def search(raw):
    trials = []

    def trial(name, idx):
        frame = encode(raw, name, idx)
        if decode(frame, name, idx) != raw:
            raise ValueError("Not lossless")
        item = dict(codec=name, indices=idx, bytes=len(frame))
        trials.append(item)
        return item

    names = ["Deflate", "Bzip2", "Zstd 9", "Zstd 19", "LZMA"]
    for name in names:
        for idx in [[], list(range(3)), list(range(3, 14)), list(range(len(PHRASES)))]:
            trial(name, idx)
    best = min(trials, key=lambda t: t["bytes"])
    # Greedily mutate the best pipeline, keeping only improvements.
    for i in range(len(PHRASES)):
        candidate = trial(best["codec"], sorted(set(best["indices"]) ^ {i}))
        if candidate["bytes"] < best["bytes"]:
            best = candidate
    return trials, best


def run(path, save=None):
    start = time.monotonic()
    with zipfile.ZipFile(path) as z:
        if z.getinfo("enwik9").file_size != 1_000_000_000:
            raise ValueError("Expected enwik9")
        with z.open("enwik9") as f:
            trials, best = search(f.read(1_000_000))
        name = best["codec"]
        idx = best["indices"]
        header = json.dumps(best).encode() + b"\n"
        print("Frozen pipeline", best, flush=True)
        size = len(header)
        base = len(header)
        count = 0
        blocks = []
        if save:
            save.write(header)
        with z.open("enwik9") as f:
            while raw := f.read(BLOCK):
                frame = encode(raw, name, idx)
                if decode(frame, name, idx) != raw:
                    raise RuntimeError("Corrupt frame")
                if save:
                    save.write(frame)
                # Compare against same codec without the learned substitutions.
                plain = len(encode(raw, name, [])) if idx else len(frame)
                count += len(raw)
                size += len(frame)
                base += plain
                blocks.append([len(frame), plain])
                if len(blocks) % 10 == 0:
                    print(count, size, flush=True)
        if count != 1_000_000_000:
            raise RuntimeError("Truncated")
        return dict(
            record=RECORD,
            ceiling=99_420_424,
            original=count,
            archive=size,
            plain=base,
            blocks=blocks,
            elapsed=round(time.monotonic() - start, 2),
            trials=trials,
            best=best,
            phrases=[PHRASES[i].decode() for i in idx],
            source="http://prize.hutter1.net/",
            rules="http://prize.hutter1.net/hrules.htm",
            dataset="https://mattmahoney.net/dc/enwik9.zip",
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("zip")
    parser.add_argument("--save", type=argparse.FileType("wb"))
    args = parser.parse_args()
    report = run(args.zip, args.save)
    DEST.write_text(json.dumps(report, indent=2) + "\n")
    print("Bytes verified", report["original"], "Archive bytes", report["archive"])
