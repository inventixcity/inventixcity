#!/usr/bin/env python3
"""Turn one day's run into the profile's panels.

Input is a directory written by render/pipeline.sh:
  run.json            manifest (date, seed, checkpoints, metrics, VM stats, palette)
  vm_XX.bin           4096-byte RGB332 framebuffers dumped by inventixVM, one per checkpoint
  vm_int8.bin         framebuffer for the INT8 model
and, optionally, data.json from collect.py with live repository numbers.

Output: hero, project tiles, the this-week strip and the private panel, each in a dark and a
light variant. Standard library only.
"""
import argparse
import base64
import json
import math
import os
import struct
import zlib

import tiles
from ui import THEMES, document, esc, human, panel, size, text

W = H = 64
SCALE = 6
FIELD = W * SCALE  # 384 px
HERO_W, HERO_H = 880, 496


def rgb332(c):
    """Decode exactly like inventixVM's gpu_update."""
    r = c & 0xE0
    g = (c & 0x1C) << 3
    b = (c & 0x03) << 6
    r |= (r >> 3) | (r >> 6)
    g |= (g >> 3) | (g >> 6)
    b |= (b >> 2) | (b >> 4) | (b >> 6)
    return r & 0xFF, g & 0xFF, b & 0xFF


def png_chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def frame_png(raw):
    """4096 RGB332 bytes -> upscaled palette PNG (nearest neighbour, stays crisp everywhere)."""
    if len(raw) != W * H:
        raise ValueError(f"frame is {len(raw)} bytes, expected {W * H}")
    colours = sorted(set(raw))
    index = {c: i for i, c in enumerate(colours)}
    plte = b"".join(bytes(rgb332(c)) for c in colours)
    rows = []
    for y in range(H):
        line = bytearray()
        for c in raw[y * W:(y + 1) * W]:
            line.extend([index[c]] * SCALE)
        rows.extend([b"\x00" + bytes(line)] * SCALE)
    ihdr = struct.pack(">IIBBBBB", FIELD, FIELD, 8, 3, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"PLTE", plte)
            + png_chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + png_chunk(b"IEND", b""))


class Timeline:
    """Builds CSS keyframes that show an element only during given [start, end) windows."""

    def __init__(self):
        self.t = 0.0
        self.windows = {}

    def show(self, key, seconds):
        self.windows.setdefault(key, []).append((self.t, self.t + seconds))
        self.t += seconds

    def keyframes(self, name, windows, total):
        eps = 0.001
        pct = lambda s: max(0.0, min(100.0, s / total * 100))
        steps = [f"0%{{opacity:{1 if windows[0][0] <= 0 else 0}}}"]
        for a, b in windows:
            if a > 0:
                steps.append(f"{pct(a) - eps:.3f}%{{opacity:0}}{pct(a):.3f}%{{opacity:1}}")
            if b < total:
                steps.append(f"{pct(b) - eps:.3f}%{{opacity:1}}{pct(b):.3f}%{{opacity:0}}")
        steps.append(f"100%{{opacity:{1 if windows[-1][1] >= total else 0}}}")
        return f"@keyframes {name}{{{''.join(steps)}}}"


def build(run, frames, int8_raw, theme):
    """The hero: the VM's screen on the left, today's numbers on the right."""
    t = THEMES[theme]
    pal = run.get("palette", {})
    m = run["metrics"]
    commits = run.get("commits", {})
    cps = run["checkpoints"]
    n = len(cps)
    flips = m["grid_flips"]
    pt_flips = m.get("point_flips", 0)

    # ---- schedule: raster in frame 0, train through the checkpoints, then toggle FP32/INT8 ----
    tl = Timeline()
    raster = 1.6
    tl.show("f0", raster)
    for i in range(1, n):
        tl.show(f"f{i}", 0.55 if i < n - 1 else 1.3)
    for _ in range(2):
        tl.show("q", 0.5)
        tl.show(f"f{n - 1}", 0.5)
    tl.show("q", 3.6)
    total = tl.t

    css = []
    for key, windows in tl.windows.items():
        css.append(tl.keyframes(f"k{key}", windows, total))
        css.append(f".{key}{{opacity:{1 if key == 'q' else 0};animation:k{key} {total:.2f}s linear infinite both}}")
    # A screen-coloured cover slides down one VM row at a time, the way field.asm writes VRAM.
    rp = raster / total * 100
    steps = "".join(f"{(i / H) * rp:.3f}%{{transform:translateY({i * SCALE}px)}}" for i in range(H + 1))
    css.append(f"@keyframes raster{{{steps}100%{{transform:translateY({FIELD}px)}}}}")
    css.append(f".cover{{transform:translateY({FIELD}px);animation:raster {total:.2f}s steps(1,end) infinite}}")
    css.append(f"@keyframes beam{{0%{{opacity:1}}{rp - 0.001:.3f}%{{opacity:1}}{rp:.3f}%,100%{{opacity:0}}}}")
    css.append(f".beam{{opacity:0;animation:raster {total:.2f}s steps(1,end) infinite,beam {total:.2f}s linear infinite}}")

    # ---- loss curve, log scale, drawn in step with the checkpoints ----
    sx, sy, sw, sh = 456, 248, 400, 56
    logs = [math.log10(max(cp["loss"], 1e-12)) for cp in cps]
    lo, hi = min(logs), max(logs)
    pts = [(sx + sw * i / max(1, n - 1), sy + sh - (v - lo) / ((hi - lo) or 1.0) * sh) for i, v in enumerate(logs)]
    seg = [math.dist(pts[i], pts[i + 1]) for i in range(n - 1)]
    length = sum(seg) or 1.0
    dash = [f"0%{{stroke-dashoffset:{length:.1f}}}"]
    done = 0.0
    for i in range(1, n):
        a, b = tl.windows[f"f{i}"][0]
        dash.append(f"{a / total * 100:.3f}%{{stroke-dashoffset:{length - done:.1f}}}")
        done += seg[i - 1]
        dash.append(f"{min(b, a + 0.4) / total * 100:.3f}%{{stroke-dashoffset:{length - done:.1f}}}")
    dash.append("100%{stroke-dashoffset:0}")
    css.append(f"@keyframes draw{{{''.join(dash)}}}")
    css.append(f".loss{{stroke-dasharray:{length:.1f};stroke-dashoffset:0;animation:draw {total:.2f}s linear infinite}}")
    css.append("@keyframes play{0%{transform:scaleX(0)}100%{transform:scaleX(1)}}")
    css.append(f".play{{transform-box:fill-box;transform-origin:left;animation:play {total:.2f}s linear infinite}}")

    # ---- words ----
    date_label = run["date_label"]
    changed = {0: "no cell changes", 1: "1 of 4,096 cells changes"}.get(flips, f"{flips:,} of 4,096 cells change")
    title = f"inventixVM drawing an ML-Framework classifier, {date_label}: {changed} class after INT8 quantization"
    desc = (f"Seed {run['seed']}. A {m['params']}-parameter MLP trained for {m['epochs']} epochs "
            f"(FP32 test accuracy {m['fp32_test_acc'] * 100:.1f}%, INT8 {m['int8_test_acc'] * 100:.1f}%), "
            f"rasterized into a 64x64 RGB332 framebuffer by a guest program running "
            f"{run['vm']['instructions']:,} instructions.")
    headline = f"{flips} cell{'s' if flips != 1 else ''} flipped" if flips else "no cell flipped"
    points = (f"{pt_flips} test point{'s' if pt_flips != 1 else ''} changed class" if pt_flips
              else "no test point changed class")

    out = [panel(t, 0, 0, HERO_W, HERO_H, "Umer Fraz Ahmed · systems in C, products in Rust, TS and Flutter",
                 f"daily run · {date_label}", "ok")]

    # Screen
    fx, fy = 28, 70
    out.append(f'<defs><clipPath id="scr"><rect x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}"/></clipPath></defs>')
    out.append(f'<rect x="{fx - 8}" y="{fy - 8}" width="{FIELD + 16}" height="{FIELD + 16}" rx="10" fill="{t["screen"]}" stroke="{t["edge"]}"/>')
    out.append('<g clip-path="url(#scr)">')
    for i, raw in enumerate(frames):
        uri = "data:image/png;base64," + base64.b64encode(frame_png(raw)).decode()
        out.append(f'<image class="f{i}" x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}" xlink:href="{uri}"/>')
    uri = "data:image/png;base64," + base64.b64encode(frame_png(int8_raw)).decode()
    out.append(f'<image class="q" x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}" xlink:href="{uri}"/>')
    out.append(f'<g class="cover"><rect x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}" fill="{t["screen"]}"/></g>')
    out.append(f'<g class="beam"><rect x="{fx}" y="{fy}" width="{FIELD}" height="{SCALE}" fill="#ffffff" opacity=".22"/></g>')
    out.append("</g>")
    out.append(text(t, fx, fy + FIELD + 30, f"VRAM 0xA000 · 64×64 · RGB332 · {human(run['vm']['instructions'])} instructions",
                    11, "muted", "m"))

    # Readout
    x0 = 456
    out.append(text(t, x0, 92, "WHERE DID EIGHT BITS CHANGE THE ANSWER?", 11, "muted", "m", extra=' letter-spacing=".12em"'))
    big = f"{flips}"
    out.append(text(t, x0 - 3, 166, big, 72, "accent_text", weight=700))
    lx = x0 + len(big) * 42 + 14
    out.append(text(t, lx, 134, "cells changed class" if flips != 1 else "cell changed class", 16, weight=600))
    out.append(text(t, lx, 156, "when the model went INT8", 16, "muted"))

    for i, cp in enumerate(cps):
        out.append(f'<g class="f{i}">{text(t, x0, 210, f"FP32 · epoch {cp["epoch"]}", 15, weight=600)}'
                   f'{text(t, x0 + 160, 210, f"loss {cp["loss"]:.4f}", 13, "muted", "m")}</g>')
    out.append(f'<g class="q">{text(t, x0, 210, f"INT8 · {headline}", 15, "accent_text", weight=600)}'
               f'{text(t, x0, 230, f"of 4,096 grid cells · {points}", 12, "muted", "m")}</g>')

    out.append(f'<line x1="{sx}" y1="{sy + sh + .5}" x2="{sx + sw}" y2="{sy + sh + .5}" stroke="{t["rule"]}"/>')
    out.append(f'<polyline class="loss" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" '
               f'stroke="{t["fg"]}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>')
    for x, y in pts:
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="{t["muted"]}"/>')
    out.append(f'<rect class="play" x="{sx}" y="{sy + sh + 6}" width="{sw}" height="2" fill="{t["accent"]}"/>')
    out.append(text(t, sx, sy + sh + 24, f"training loss, log scale · {n} checkpoints", 11, "muted", "m"))

    rows = [
        ("test accuracy", f"FP32 {m['fp32_test_acc'] * 100:.1f}%   INT8 {m['int8_test_acc'] * 100:.1f}%"),
        ("weights", f"{size(m['weights_bytes_fp32'])} → {size(m['weights_bytes_int8'])} · {m['params']} params"),
        ("trained by", f"ML-Framework {commits.get('ML-Framework', '')} · {m['train_ms']:.0f} ms"),
        ("drawn by", f"inventixVM {commits.get('inventixVM', '')} · {run['vm']['frames']} frames"),
    ]
    y = 364
    for k, v in rows:
        out.append(text(t, x0, y, k, 12.5, "muted", "m"))
        out.append(text(t, x0 + 124, y, v, 12.5, "fg", "m"))
        y += 24

    lx = x0
    for key, label in (("class0", "class 0"), ("class1", "class 1"), ("flip", "INT8 changed")):
        colour = pal.get(key, t["accent"] if key == "flip" else t["muted"])
        out.append(f'<rect x="{lx}" y="{466}" width="10" height="10" rx="2" fill="{esc(colour)}"/>')
        out.append(text(t, lx + 17, 475, label, 11.5, "muted", "m"))
        lx += 124
    return document(HERO_W, HERO_H, title, desc, "".join(css), "".join(out))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run_dir")
    ap.add_argument("--out", default=".")
    ap.add_argument("--data", help="data.json from collect.py")
    ap.add_argument("--vm-source", help="examples/field.asm, shown in the inventixVM tile")
    ap.add_argument("--only", help="comma-separated panel names to write, e.g. hero")
    ap.add_argument("--freeze", type=float, help="debug: pause every animation at this many seconds")
    args = ap.parse_args()

    run = load(os.path.join(args.run_dir, "run.json"))
    frames = []
    for cp in run["checkpoints"]:
        with open(os.path.join(args.run_dir, cp["frame"]), "rb") as f:
            frames.append(f.read())
    with open(os.path.join(args.run_dir, run["int8_frame"]), "rb") as f:
        int8_raw = f.read()
    data = load(args.data) if args.data else {}
    source = ""
    if args.vm_source:
        with open(args.vm_source, encoding="utf-8") as f:
            source = f.read()
    projects = load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects.json"))

    os.makedirs(args.out, exist_ok=True)
    for theme in THEMES:
        outputs = {
            "hero": build(run, frames, int8_raw, theme),
            "vm": tiles.tile_vm(run, data, source, theme),
            "ml": tiles.tile_ml(run, data, theme),
            "db": tiles.tile_db(data, theme),
            "exam": tiles.tile_exam(data, theme),
            "debug": tiles.tile_404(data, theme),
            "tor": tiles.tile_tor(data, theme),
            "seeds": tiles.panel_seeds(data, theme),
            "stats": tiles.panel_stats(data, theme),
            "week": tiles.strip_week(data, theme),
            "private": tiles.panel_private(projects["private"], theme),
        }
        for name, svg in outputs.items():
            if args.only and name not in args.only.split(","):
                continue
            if args.freeze is not None:
                svg = svg.replace("</style>", f"*{{animation-play-state:paused!important;"
                                              f"animation-delay:-{args.freeze}s!important}}</style>")
            path = os.path.join(args.out, f"{name}-{theme}.svg")
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(svg)
            print(f"{path}: {len(svg.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
