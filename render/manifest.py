#!/usr/bin/env python3
"""Collect one run's outputs into run.json for render.py.

Everything here is read from files the engines wrote. The legend colours are sampled from the
VM's own frames (the pixel under a class-0 point, a class-1 point and a flipped cell), so the
legend cannot drift from what field.asm actually draws.
"""
import argparse
import datetime
import glob
import json
import os

from render import rgb332


def hexcolour(c):
    return "#%02x%02x%02x" % rgb332(c)


def points(frame):
    table = frame[4096:4352]
    for i in range(0, 256, 4):
        x, y, label, flags = table[i:i + 4]
        if flags & 1:
            yield x, y, label, flags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("day")
    ap.add_argument("--ml-commit", default="")
    ap.add_argument("--vm-commit", default="")
    args = ap.parse_args()

    with open(os.path.join(args.run, "ml", "metrics.json")) as f:
        metrics = json.load(f)
    n = metrics["checkpoints"]
    frames = sorted(glob.glob(os.path.join(args.run, "vm_[0-9]*.bin")))
    if len(frames) != n or len(metrics["loss"]) != n:
        raise SystemExit(f"expected {n} checkpoints, found {len(frames)} frames and {len(metrics['loss'])} losses")

    checkpoints = []
    for i, path in enumerate(frames):
        checkpoints.append({
            "frame": os.path.basename(path),
            "epoch": i * metrics["epochs"] // (n - 1),  # same rule as examples/moons.c
            "loss": metrics["loss"][i],
        })

    stats = []
    for path in frames + [os.path.join(args.run, "vm_int8.bin")]:
        with open(path[:-4] + ".json") as f:
            s = json.load(f)
        if s["exit_reason"] != "hlt" or s["presents"] != 1:
            raise SystemExit(f"{path}: guest ended with {s}")
        stats.append(s)

    with open(os.path.join(args.run, "ml", "frame_int8.bin"), "rb") as f:
        source = f.read()
    with open(os.path.join(args.run, "ml", "flips.bin"), "rb") as f:
        mask = f.read()
    with open(os.path.join(args.run, "vm_int8.bin"), "rb") as f:
        drawn = f.read()
    palette = {}
    for x, y, label, flags in points(source):
        if not flags & 4:
            palette.setdefault(f"class{label}", hexcolour(drawn[y * 64 + x]))
    flipped = [i for i, v in enumerate(mask) if v]
    palette["flip"] = hexcolour(drawn[flipped[0]]) if flipped else hexcolour(0xF4)

    day = datetime.date.fromisoformat(args.day)
    run = {
        "date": args.day,
        "date_label": f"{day.day} {day:%b %Y}",
        "seed": metrics["seed"],
        "checkpoints": checkpoints,
        "int8_frame": "vm_int8.bin",
        "metrics": metrics,
        "vm": {
            "instructions": sum(s["retired_instructions"] for s in stats),
            "frames": sum(s["presents"] for s in stats),
            "wall_ms": sum(s["wall_ms"] for s in stats),
        },
        "palette": palette,
        "commits": {"ML-Framework": args.ml_commit, "inventixVM": args.vm_commit},
    }
    with open(os.path.join(args.run, "run.json"), "w") as f:
        json.dump(run, f, indent=1)


if __name__ == "__main__":
    main()
