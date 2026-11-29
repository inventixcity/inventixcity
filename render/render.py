#!/usr/bin/env python3
"""Turn one day's run into the animated hero SVGs.

Input is a directory written by render/pipeline.sh:
  run.json            manifest (date, seed, checkpoints, metrics, VM stats, palette)
  vm_XX.bin           4096-byte RGB332 framebuffers dumped by inventixVM, one per checkpoint
  vm_int8.bin         framebuffer for the INT8 model

Output: hero-dark.svg and hero-light.svg. Standard library only.
"""
import argparse
import base64
import json
import math
import os
import struct
import zlib

W = H = 64
SCALE = 6
FIELD = W * SCALE  # 384 px

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

THEMES = {
    "dark": {"fg": "#e6edf3", "muted": "#9198a1", "rule": "#3d444d", "frame": "#30363d"},
    "light": {"fg": "#1f2328", "muted": "#59636e", "rule": "#d1d9e0", "frame": "#d1d9e0"},
}
SCREEN = "#05070a"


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


def human_count(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f} M"
    if n >= 10_000:
        return f"{n / 1000:.0f} k"
    return f"{n:,}"


def human_bytes(n):
    return f"{n / 1024:.1f} KB" if n >= 1024 else f"{n} B"


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Timeline:
    """Builds CSS keyframes that show an element only during given [start, end) windows."""

    def __init__(self):
        self.t = 0.0
        self.windows = {}  # key -> list of (start, end)
        self.rules = []

    def show(self, key, seconds):
        self.windows.setdefault(key, []).append((self.t, self.t + seconds))
        self.t += seconds

    def keyframes(self, name, windows, total):
        eps = 0.001
        pct = lambda s: max(0.0, min(100.0, s / total * 100))
        steps = []
        first_on = windows and windows[0][0] <= 0
        steps.append(f"0%{{opacity:{1 if first_on else 0}}}")
        for a, b in windows:
            if a > 0:
                steps.append(f"{pct(a) - eps:.3f}%{{opacity:0}}{pct(a):.3f}%{{opacity:1}}")
            if b < total:
                steps.append(f"{pct(b) - eps:.3f}%{{opacity:1}}{pct(b):.3f}%{{opacity:0}}")
        last_on = windows and windows[-1][1] >= total
        steps.append(f"100%{{opacity:{1 if last_on else 0}}}")
        return f"@keyframes {name}{{{''.join(steps)}}}"


def build(run, frames, int8_raw, theme):
    c = THEMES[theme]
    pal = run.get("palette", {})
    cls0, cls1, flip = pal.get("class0", "#3fb6a8"), pal.get("class1", "#b48ead"), pal.get("flip", "#f2a33a")
    m = run["metrics"]
    commits = run.get("commits", {})
    cps = run["checkpoints"]
    n = len(cps)
    flips = m["grid_flips"]
    pt_flips = m.get("point_flips", 0)

    # ---- schedule ----------------------------------------------------------------------
    tl = Timeline()
    RASTER = 1.6
    tl.show("f0", RASTER)
    raster_end = tl.t
    for i in range(1, n):
        tl.show(f"f{i}", 0.55 if i < n - 1 else 1.3)
    for _ in range(2):
        tl.show("q", 0.5)
        tl.show(f"f{n - 1}", 0.5)
    tl.show("q", 3.6)
    total = tl.t
    final_keys = {"q"}  # what a still image (reduced motion / no animation) shows

    # Labels follow the same windows as the frames they describe.
    css = []
    anim_keys = list(tl.windows)
    for key in anim_keys:
        css.append(tl.keyframes(f"k{key}", tl.windows[key], total))
        base = 1 if key in final_keys else 0
        css.append(f".{key}{{opacity:{base};animation:k{key} {total:.2f}s linear infinite both}}")

    # Raster: a screen-coloured cover slides down one VM row (6 px) at a time, revealing frame 0
    # the way the guest program writes VRAM: top to bottom.
    # One keyframe per row with steps(1,end) between them gives a row-at-a-time reveal that then
    # holds off-screen for the rest of the loop.
    rp = raster_end / total * 100
    raster_steps = "".join(f"{(i / H) * rp:.3f}%{{transform:translateY({i * SCALE}px)}}" for i in range(H + 1))
    css.append(f"@keyframes raster{{{raster_steps}100%{{transform:translateY({FIELD}px)}}}}")
    css.append(f".cover{{transform:translateY({FIELD}px);animation:raster {total:.2f}s steps(1,end) infinite}}")
    css.append(f"@keyframes beam{{0%{{opacity:1}}{rp - 0.001:.3f}%{{opacity:1}}{rp:.3f}%,100%{{opacity:0}}}}")
    css.append(f".beam{{opacity:0;animation:raster {total:.2f}s steps(1,end) infinite,beam {total:.2f}s linear infinite}}")

    # Loss sparkline drawn in step with the checkpoints.
    spark_x, spark_y, spark_w, spark_h = 444, 150, 420, 64
    # Log scale: the loss falls by orders of magnitude and a linear axis flattens after one step.
    losses = [math.log10(max(cp["loss"], 1e-12)) for cp in cps]
    lo, hi = min(losses), max(losses)
    span = (hi - lo) or 1.0
    pts = []
    for i, l in enumerate(losses):
        x = spark_x + (spark_w * i / max(1, n - 1))
        y = spark_y + spark_h - (l - lo) / span * spark_h
        pts.append((x, y))
    seg = [((pts[i + 1][0] - pts[i][0]) ** 2 + (pts[i + 1][1] - pts[i][1]) ** 2) ** 0.5 for i in range(n - 1)]
    length = sum(seg) or 1.0
    dash_steps = [f"0%{{stroke-dashoffset:{length:.1f}}}"]
    done = 0.0
    for i in range(1, n):
        a, b = tl.windows[f"f{i}"][0]
        done += seg[i - 1]
        dash_steps.append(f"{a / total * 100:.3f}%{{stroke-dashoffset:{length - done + seg[i - 1]:.1f}}}")
        dash_steps.append(f"{min(b, a + 0.4) / total * 100:.3f}%{{stroke-dashoffset:{length - done:.1f}}}")
    dash_steps.append("100%{stroke-dashoffset:0}")
    css.append(f"@keyframes draw{{{''.join(dash_steps)}}}")
    css.append(f".loss{{stroke-dasharray:{length:.1f};stroke-dashoffset:0;animation:draw {total:.2f}s linear infinite}}")

    # Playhead under the sparkline.
    css.append(f"@keyframes play{{0%{{transform:scaleX(0)}}100%{{transform:scaleX(1)}}}}")
    css.append(f".play{{transform-box:fill-box;transform-origin:left;transform:scaleX(1);animation:play {total:.2f}s linear infinite}}")

    css.append("@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    css.append(f".mono{{font-family:{MONO}}}.sans{{font-family:{SANS}}}")

    # ---- markup ------------------------------------------------------------------------
    fx, fy = 16, 16
    out = []
    date_label = run["date_label"]
    changed = {0: "no cell changes", 1: "1 of 4,096 cells changes"}.get(flips, f"{flips:,} of 4,096 cells change")
    title = (f"inventixVM drawing an ML-Framework classifier, {date_label}: "
             f"{changed} class after INT8 quantization")
    desc = (f"Seed {run['seed']}. A {m['params']}-parameter MLP trained for {m['epochs']} epochs "
            f"(FP32 test accuracy {m['fp32_test_acc'] * 100:.1f}%, INT8 {m['int8_test_acc'] * 100:.1f}%), "
            f"rasterized into a 64x64 RGB332 framebuffer by a guest program running "
            f"{run['vm']['instructions']:,} instructions.")
    out.append(f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="880" height="440" viewBox="0 0 880 440" role="img" aria-labelledby="t d">')
    out.append(f'<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>')
    out.append(f"<style>{''.join(css)}</style>")
    out.append(f'<defs><clipPath id="scr"><rect x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}"/></clipPath></defs>')

    # Screen
    out.append(f'<rect x="{fx - 8}" y="{fy - 8}" width="{FIELD + 16}" height="{FIELD + 16}" rx="10" '
               f'fill="{SCREEN}" stroke="{c["frame"]}"/>')
    out.append('<g clip-path="url(#scr)">')
    for i, raw in enumerate(frames):
        uri = "data:image/png;base64," + base64.b64encode(frame_png(raw)).decode()
        out.append(f'<image class="f{i}" x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}" xlink:href="{uri}"/>')
    uri = "data:image/png;base64," + base64.b64encode(frame_png(int8_raw)).decode()
    out.append(f'<image class="q" x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}" xlink:href="{uri}"/>')
    out.append(f'<g class="cover"><rect x="{fx}" y="{fy}" width="{FIELD}" height="{FIELD}" fill="{SCREEN}"/></g>')
    out.append(f'<g class="beam"><rect x="{fx}" y="{fy}" width="{FIELD}" height="{SCALE}" fill="#ffffff" opacity=".22"/></g>')
    out.append("</g>")
    out.append(f'<text class="mono" x="{fx}" y="{fy + FIELD + 22}" font-size="11.5" fill="{c["muted"]}" '
               f'letter-spacing=".04em">VRAM 0xA000 · 64×64 · RGB332 · {human_count(run["vm"]["instructions"])} instructions</text>')

    # Readout
    x0 = 444
    out.append(f'<text class="mono" x="{x0}" y="34" font-size="12" fill="{c["muted"]}" letter-spacing=".14em">'
               f'DAILY RUN · {esc(date_label.upper())} · SEED {run["seed"]}</text>')

    for i, cp in enumerate(cps):
        out.append(f'<g class="f{i}">'
                   f'<text class="sans" x="{x0}" y="84" font-size="34" font-weight="600" fill="{c["fg"]}">FP32 · epoch {cp["epoch"]}</text>'
                   f'<text class="mono" x="{x0}" y="114" font-size="14" fill="{c["muted"]}">loss {cp["loss"]:.4f}'
                   f'{"   train acc " + format(cp["train_acc"] * 100, ".1f") + "%" if "train_acc" in cp else ""}</text></g>')
    flip_line = (f"{flips} cell{'s' if flips != 1 else ''} flipped" if flips else "no cell flipped")
    sub = (f"of 4,096 on the grid · " + (f"{pt_flips} test point{'s' if pt_flips != 1 else ''} changed class"
                                          if pt_flips else "no test point changed class"))
    out.append(f'<g class="q">'
               f'<text class="sans" x="{x0}" y="84" font-size="34" font-weight="600" fill="{c["fg"]}">INT8 · {esc(flip_line)}</text>'
               f'<text class="mono" x="{x0}" y="114" font-size="14" fill="{c["muted"]}">{esc(sub)}</text></g>')

    # Sparkline
    out.append(f'<line x1="{spark_x}" y1="{spark_y + spark_h + 0.5}" x2="{spark_x + spark_w}" y2="{spark_y + spark_h + 0.5}" stroke="{c["rule"]}"/>')
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    out.append(f'<polyline class="loss" points="{poly}" fill="none" stroke="{c["fg"]}" stroke-width="1.6" '
               f'stroke-linejoin="round" stroke-linecap="round"/>')
    for i, (x, y) in enumerate(pts):
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.2" fill="{c["muted"]}"/>')
    out.append(f'<rect class="play" x="{spark_x}" y="{spark_y + spark_h + 6}" width="{spark_w}" height="2" fill="{flip}"/>')
    out.append(f'<text class="mono" x="{spark_x}" y="{spark_y - 10}" font-size="11.5" fill="{c["muted"]}" letter-spacing=".08em">TRAINING LOSS, LOG SCALE · {n} CHECKPOINTS</text>')

    # Stats table
    rows = [
        ("test accuracy", f"FP32 {m['fp32_test_acc'] * 100:.1f}%   INT8 {m['int8_test_acc'] * 100:.1f}%"),
        ("weights", f"{human_bytes(m['weights_bytes_fp32'])} → {human_bytes(m['weights_bytes_int8'])}   ({m['params']} params)"),
        ("trained by", f"ML-Framework {commits.get('ML-Framework', '')} · {m['train_ms']:.0f} ms · {m.get('backend', 'scalar')}"),
        ("drawn by", f"inventixVM {commits.get('inventixVM', '')} · {run['vm']['frames']} frames · {run['vm']['wall_ms']:.0f} ms"),
    ]
    y = 270
    for k, v in rows:
        out.append(f'<text class="mono" x="{x0}" y="{y}" font-size="13.5" fill="{c["muted"]}">{esc(k)}</text>')
        out.append(f'<text class="mono" x="{x0 + 132}" y="{y}" font-size="13.5" fill="{c["fg"]}">{esc(v)}</text>')
        y += 26

    # Legend: swatches use the exact decoded VM colours.
    y = 392
    lx = x0
    for colour, label in ((cls0, "class 0"), (cls1, "class 1"), (flip, "INT8 changed")):
        out.append(f'<rect x="{lx}" y="{y - 10}" width="11" height="11" fill="{colour}"/>')
        out.append(f'<text class="mono" x="{lx + 18}" y="{y}" font-size="12.5" fill="{c["muted"]}">{label}</text>')
        lx += 128
    out.append("</svg>")
    return "".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run_dir")
    ap.add_argument("--out", default=".")
    ap.add_argument("--freeze", type=float, help="debug: pause every animation at this many seconds")
    args = ap.parse_args()
    with open(os.path.join(args.run_dir, "run.json"), encoding="utf-8") as f:
        run = json.load(f)
    frames = []
    for cp in run["checkpoints"]:
        with open(os.path.join(args.run_dir, cp["frame"]), "rb") as f:
            frames.append(f.read())
    with open(os.path.join(args.run_dir, run["int8_frame"]), "rb") as f:
        int8_raw = f.read()
    os.makedirs(args.out, exist_ok=True)
    for theme in THEMES:
        svg = build(run, frames, int8_raw, theme)
        if args.freeze is not None:
            svg = svg.replace("</style>", f"*{{animation-play-state:paused!important;animation-delay:-{args.freeze}s!important}}</style>")
        path = os.path.join(args.out, f"hero-{theme}.svg")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
        print(f"{path}: {len(svg.encode()) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
