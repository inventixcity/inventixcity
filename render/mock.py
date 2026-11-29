#!/usr/bin/env python3
"""Write a fake run directory so the renderer can be previewed without building the engines.

The frames imitate what examples/field.asm produces (RGB332, a two-hue ramp through a dark
neutral, a bright decision contour and plus-shaped points), so layout work matches reality.
"""
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render import rgb332  # noqa: E402

W = H = 64


def c332(r, g, b):
    return (max(0, min(7, r)) << 5) | (max(0, min(7, g)) << 2) | max(0, min(3, b))


CLASS0 = (0, 5, 3)   # teal
CLASS1 = (5, 1, 3)   # violet
NEUTRAL = (1, 1, 1)
CONTOUR = (6, 6, 3)
FLIP = (7, 5, 0)


def ramp(p):
    t = abs(p - 0.5) * 2
    tgt = CLASS1 if p >= 0.5 else CLASS0
    return c332(*(round(n + (t ** 0.8) * (m - n)) for n, m in zip(NEUTRAL, tgt)))


def field(x, y, sharp, wobble):
    u, v = x / W * 3 - 0.5, y / H * 2 - 0.5
    d = v - 0.45 * math.sin(u * 2.1 + wobble) - 0.1
    return 1 / (1 + math.exp(-sharp * d))


def frame(sharp, wobble, points, flips=()):
    px = bytearray(W * H)
    probs = [[field(x + 0.5, y + 0.5, sharp, wobble) for x in range(W)] for y in range(H)]
    for y in range(H):
        for x in range(W):
            p = probs[y][x]
            edge = x + 1 < W and (probs[y][x + 1] >= 0.5) != (p >= 0.5) or \
                y + 1 < H and (probs[y + 1][x] >= 0.5) != (p >= 0.5)
            px[y * W + x] = c332(*CONTOUR) if edge and sharp > 2 else ramp(p)
    for (x, y) in flips:
        px[y * W + x] = c332(*FLIP)
    for (x, y, label, test, flipped) in points:
        col = c332(*FLIP) if flipped else c332(*(CLASS1 if label else CLASS0))
        for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            if 0 <= x + dx < W and 0 <= y + dy < H:
                px[(y + dy) * W + x + dx] = col
        if test:
            px[y * W + x] = 0
    return bytes(px)


def main(out):
    random.seed(7)
    os.makedirs(out, exist_ok=True)
    points = []
    for i in range(44):
        label = i % 2
        t = random.uniform(0, math.pi)
        x = (math.cos(t) if label == 0 else 1 - math.cos(t)) * 18 + 16 + random.uniform(-3, 3)
        y = (math.sin(t) * -1 if label == 0 else math.sin(t) - 0.5) * 16 + 34 + random.uniform(-3, 3)
        points.append((int(x), int(y), label, i % 4 == 0, False))
    cps = []
    n = 8
    for i in range(n):
        sharp = 0.4 + i * 1.6
        cps.append({"epoch": i * 100, "loss": 0.69 * math.exp(-i / 2.2) + 0.03, "frame": f"vm_{i:02d}.bin"})
        with open(os.path.join(out, f"vm_{i:02d}.bin"), "wb") as f:
            f.write(frame(sharp, 0.6 - i * 0.05, points))
    flips = [(30 + k, 31 - k // 2) for k in range(5)]
    pts = list(points)
    pts[5] = pts[5][:4] + (True,)
    with open(os.path.join(out, "vm_int8.bin"), "wb") as f:
        f.write(frame(0.4 + (n - 1) * 1.6, 0.6 - (n - 1) * 0.05, pts, flips))
    run = {
        "date": "2026-11-30", "date_label": "30 Nov 2026", "seed": 20261130,
        "checkpoints": cps, "int8_frame": "vm_int8.bin",
        "metrics": {"seed": 20261130, "epochs": 700, "checkpoints": n, "params": 337, "train_ms": 212.4,
                    "fp32_test_acc": 0.984, "int8_test_acc": 0.979, "grid_flips": 5, "point_flips": 1,
                    "weights_bytes_fp32": 1348, "weights_bytes_int8": 401, "backend": "avx2"},
        "vm": {"instructions": 1923441, "frames": n + 1, "wall_ms": 38.2},
        "palette": {k: "#%02x%02x%02x" % rgb332(c332(*v)) for k, v in (("class0", CLASS0), ("class1", CLASS1), ("flip", FLIP))},
    }
    with open(os.path.join(out, "run.json"), "w") as f:
        json.dump(run, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "mock-run")
