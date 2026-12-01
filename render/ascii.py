"""The three profile panels, drawn as character art.

Every character sits on a fixed cell grid (CW x CH pixels). Each string is its own <text> placed
by column, so a font without box-drawing glyphs can only misplace that one string, never the grid.
The field is a transliteration of inventixVM's framebuffer: each 1x2 block of VM pixels becomes one
character chosen from the pixel colours field.asm wrote.
"""
import datetime
import math

from ui import MONO, esc

CW, CH = 6.6, 13.0   # cell size at 11 px monospace
FONT = 11

THEMES = {
    "dark": {"bg": "#0b0f14", "line": "#2a323d", "dim": "#4b5563", "muted": "#7d8590", "fg": "#c9d1d9",
             "hi": "#f0f6fc", "amber": "#ffb600", "green": "#3fb950", "blue": "#6db6ff", "red": "#f85149"},
    "light": {"bg": "#f6f8fa", "line": "#c9d1d9", "dim": "#a0a8b2", "muted": "#59636e", "fg": "#1f2328",
              "hi": "#0d1117", "amber": "#b07800", "green": "#1a7f37", "blue": "#0969da", "red": "#cf222e"},
}

# field.asm palette -> (character, colour role). Order in PRIORITY decides which pixel of a 1x2
# block wins: flips, then points, then the contour, then the shading ramp.
GLYPHS = {
    0xF4: ("@", "amber"), 0xDB: ("x", "hi"), 0x77: ("o", "blue"), 0xB6: ("#", "fg"),
    0x49: (":", "muted"), 0x25: ("-", "dim"), 0x05: (".", "blue_dim"), 0x01: (".", "navy"), 0x00: (" ", None),
}
PRIORITY = [0xF4, 0xDB, 0x77, 0xB6, 0x49, 0x25, 0x05, 0x01, 0x00]
FIELD_COLOURS = {"dark": {"blue_dim": "#2f5f9e", "navy": "#1c2f55"}, "light": {"blue_dim": "#7aa7d9", "navy": "#b9cbe3"}}

# A 3x5 block font for the big flip count.
DIGITS = {
    "0": ["███", "█ █", "█ █", "█ █", "███"], "1": [" ██", "  █", "  █", "  █", "  █"],
    "2": ["███", "  █", "███", "█  ", "███"], "3": ["███", "  █", "███", "  █", "███"],
    "4": ["█ █", "█ █", "███", "  █", "  █"], "5": ["███", "█  ", "███", "  █", "███"],
    "6": ["███", "█  ", "███", "█ █", "███"], "7": ["███", "  █", "  █", "  █", "  █"],
    "8": ["███", "█ █", "███", "█ █", "███"], "9": ["███", "█ █", "███", "  █", "███"],
}
SPARK = " ▁▂▃▄▅▆▇█"


class Canvas:
    def __init__(self, cols, rows, theme):
        self.cols, self.rows, self.t = cols, rows, THEMES[theme]
        self.theme = theme
        self.parts = []
        self.css = []

    def colour(self, role):
        return self.t.get(role) or FIELD_COLOURS[self.theme].get(role) or role

    def put(self, col, row, s, role="fg", cls=None, weight=None):
        if not s.strip():
            return
        lead = len(s) - len(s.lstrip(" "))
        s = s.rstrip(" ")[lead:]
        attrs = f' class="{cls}"' if cls else ""
        attrs += f' font-weight="{weight}"' if weight else ""
        # textLength pins every string to the grid whatever the font's advance width is.
        self.parts.append(f'<text x="{(col + lead) * CW:.1f}" y="{row * CH + 10:.1f}" fill="{self.colour(role)}"'
                          f' textLength="{len(s) * CW:.1f}" lengthAdjust="spacingAndGlyphs" xml:space="preserve"'
                          f'{attrs}>{esc(s)}</text>')

    def raw(self, markup):
        self.parts.append(markup)

    def cell(self, col, row, role, w=1.0, h=1.0, x_off=0.0):
        """A solid block on the character grid, bottom-aligned within its row (w and h in cells)."""
        hh = max(1.0, h * (CH - 2))
        self.parts.append(f'<rect x="{(col + x_off) * CW + .5:.1f}" y="{row * CH + 1 + (CH - 2) - hh:.1f}" '
                          f'width="{max(1.0, w * CW - 1):.1f}" height="{hh:.1f}" rx="1" fill="{self.colour(role)}"/>')

    def hbar(self, col, row, width, frac, role, track="line"):
        """A horizontal bar `width` cells long: a thin track with a filled part on top."""
        y = row * CH + CH / 2 - 3
        self.parts.append(f'<rect x="{col * CW:.1f}" y="{y + 2:.1f}" width="{width * CW:.1f}" height="2" '
                          f'rx="1" fill="{self.colour(track)}"/>')
        if frac > 0:
            self.parts.append(f'<rect x="{col * CW:.1f}" y="{y:.1f}" width="{max(2.0, width * CW * frac):.1f}" '
                              f'height="6" rx="1.5" fill="{self.colour(role)}"/>')

    def spark(self, col, row, values, role, last_role=None, rows=1):
        """One column per value, `rows` cells tall, height proportional to the value."""
        top = max(values) or 1
        for i, v in enumerate(values):
            r = last_role if (last_role and i == len(values) - 1) else role
            if not v:
                self.cell(col + i, row + rows - 1, "line", w=0.8, h=0.12)
                continue
            total = v / top * rows
            for k in range(rows):
                part = min(1.0, max(0.0, total - k))
                if part > 0:
                    self.cell(col + i, row + rows - 1 - k, r, w=0.8, h=part)

    def rule(self, col, row, w, left, right, labels=(), role="line"):
        """A horizontal border with labels set into it: [(offset, text, align)], align 'l' or 'r'."""
        marks = []
        for off, label, align in labels:
            label = f" {label} "
            start = off if align == "l" else w - off - len(label)
            marks.append((start, label))
        marks.sort()
        pos = 0
        segments = []
        for start, label in marks:
            segments.append((pos, start, None))
            segments.append((start, start + len(label), label))
            pos = start + len(label)
        segments.append((pos, w, None))
        for a, b, label in segments:
            if b <= a:
                continue
            if label:
                self.put(col + a, row, label, "muted")
            else:
                line = "".join(left if i == 0 else right if i == w - 1 else "─" for i in range(a, b))
                self.put(col + a, row, line, role)

    def box(self, col, row, w, h, title=None, right=None, role="line"):
        labels = ([(2, title, "l")] if title else []) + ([(2, right, "r")] if right else [])
        self.rule(col, row, w, "╭", "╮", labels, role)
        for r in range(row + 1, row + h - 1):
            self.put(col, r, "│", role)
            self.put(col + w - 1, r, "│", role)
        self.put(col, row + h - 1, "╰" + "─" * (w - 2) + "╯", role)

    def svg(self, title, desc):
        w, h = self.cols * CW, self.rows * CH + 6
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" viewBox="0 0 {w:.1f} {h:.1f}" '
                f'role="img" aria-labelledby="t d"><title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
                f'<style>text{{font-family:{MONO};font-size:{FONT}px;white-space:pre}}{"".join(self.css)}'
                f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
                f'<rect width="100%" height="100%" rx="10" fill="{self.t["bg"]}"/>{"".join(self.parts)}</svg>')


def windows_css(name, windows, total, base):
    """opacity:1 only inside the given (start, end) windows; `base` is the still-image state."""
    eps = 0.001
    pct = lambda s: max(0.0, min(100.0, s / total * 100))
    steps = [f"0%{{opacity:{1 if windows[0][0] <= 0 else 0}}}"]
    for a, b in windows:
        if a > 0:
            steps.append(f"{pct(a) - eps:.3f}%{{opacity:0}}{pct(a):.3f}%{{opacity:1}}")
        if b < total:
            steps.append(f"{pct(b) - eps:.3f}%{{opacity:1}}{pct(b):.3f}%{{opacity:0}}")
    steps.append(f"100%{{opacity:{1 if windows[-1][1] >= total else 0}}}")
    return (f"@keyframes {name}{{{''.join(steps)}}}"
            f".{name}{{opacity:{base};animation:{name} {total:.2f}s linear infinite both}}")


def field_rows(raw):
    """64x64 RGB332 framebuffer -> 32 rows of (char, role) cells."""
    rank = {c: i for i, c in enumerate(PRIORITY)}
    rows = []
    for y in range(0, 64, 2):
        row = []
        for x in range(64):
            a, b = raw[y * 64 + x], raw[(y + 1) * 64 + x]
            best = min((a, b), key=lambda c: rank.get(c, len(PRIORITY)))
            row.append(GLYPHS.get(best, ("?", "muted")))
        rows.append(row)
    return rows


def field_markup(canvas, raw, col, row, cls):
    """One <g> holding the 32 field rows, coloured in runs; spaces keep the monospace grid."""
    out = [f'<g class="{cls}">']
    for r, cells in enumerate(field_rows(raw)):
        spans, cur, buf = [], None, ""
        for ch, role in cells:
            role = role or cur
            if role != cur and buf:
                spans.append((cur, buf))
                buf = ""
            cur = role
            buf += ch
        if buf:
            spans.append((cur, buf))
        body = "".join(f'<tspan fill="{canvas.colour(role)}">{esc(text)}</tspan>' if role else esc(text)
                       for role, text in spans)
        out.append(f'<text x="{col * CW:.1f}" y="{(row + r) * CH + 10:.1f}" textLength="{64 * CW:.1f}" '
                   f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{body}</text>')
    out.append("</g>")
    return "".join(out)


def big_number(canvas, col, row, value, role="amber"):
    """Digits from the 3x5 block font, each block one grid cell."""
    for d_i, d in enumerate(str(value)):
        for r, line in enumerate(DIGITS[d]):
            for k, ch in enumerate(line):
                if ch != " ":
                    canvas.cell(col + d_i * 8 + k * 2, row + r, role, w=2.0)
    return len(str(value)) * 8


def bar(frac, width):
    full = int(round(frac * width))
    return "█" * full + "░" * (width - full)


def sparkline(values):
    top = max(values) or 1
    return "".join(SPARK[0] if not v else SPARK[max(1, round(v / top * 8))] for v in values)


# --- 1. the field ------------------------------------------------------------------------------

def field_panel(run, frames, int8_raw, theme):
    cols, rows = 133, 37
    c = Canvas(cols, rows, theme)
    m = run["metrics"]
    cps = run["checkpoints"]
    commits = run.get("commits", {})
    c.box(0, 0, cols, rows, "inventixcity · daily run", f"{run['date_label'].lower()} · seed {run['seed']}")

    # Which checkpoints to replay: first, a few in between, last.
    n = len(cps)
    picks = sorted({0, 1, 2, n // 2, n - 1})
    timeline, t = [], 0.0
    for i, k in enumerate(picks):
        dur = 1.4 if i == 0 else (0.7 if k != n - 1 else 1.4)
        timeline.append((f"f{k}", t, t + dur))
        t += dur
    flips_windows = []
    for _ in range(2):
        flips_windows.append((t, t + 0.5)); t += 0.5
        timeline.append((f"f{n - 1}", t, t + 0.5)); t += 0.5
    flips_windows.append((t, t + 4.0)); t += 4.0
    total = t
    windows = {}
    for key, a, b in timeline:
        windows.setdefault(key, []).append((a, b))
    windows["q"] = flips_windows

    fc, fr = 3, 2
    for k in picks:
        c.css.append(windows_css(f"f{k}", windows[f"f{k}"], total, 0))
        c.raw(field_markup(c, frames[k], fc, fr, f"f{k}"))
    c.css.append(windows_css("q", windows["q"], total, 1))
    c.raw(field_markup(c, int8_raw, fc, fr, "q"))
    c.put(fc, fr + 33, f"inventixVM framebuffer 0xA000 · 64x64 · {run['vm']['instructions']:,} instructions", "dim")

    # Readout
    x = 72
    c.put(x, 3, "WHERE DID EIGHT BITS CHANGE THE ANSWER?", "muted")
    flips = m["grid_flips"]
    width = big_number(c, x, 5, flips)
    c.put(x + width + 2, 6, "cells changed class" if flips != 1 else "cell changed class", "hi", weight="600")
    c.put(x + width + 2, 8, "when the model went INT8", "muted")

    for k in picks:
        cp = cps[k]
        c.raw(f'<g class="f{k}">')
        c.put(x, 12, f"FP32  epoch {cp['epoch']:<5} loss {cp['loss']:.4f}", "fg")
        c.raw("</g>")
    pts = m.get("point_flips", 0)
    c.raw('<g class="q">')
    c.put(x, 12, f"INT8  {flips} of 4,096 cells · {pts} test point{'s' if pts != 1 else ''}", "amber")
    c.raw("</g>")

    c.put(x, 14, "─" * 56, "line")
    acc = [("fp32", m["fp32_test_acc"]), ("int8", m["int8_test_acc"])]
    for i, (label, v) in enumerate(acc):
        c.put(x, 16 + i, label, "fg" if label == "fp32" else "amber")
        c.hbar(x + 6, 16 + i, 30, v, "fg" if label == "fp32" else "amber")
        c.put(x + 38, 16 + i, f"{v * 100:5.1f}% test", "fg")
    logs = [math.log10(max(cp["loss"], 1e-12)) for cp in cps]
    lo, hi = min(logs), max(logs)
    c.put(x, 19, "loss", "fg")
    c.spark(x + 6, 19, [v - lo + 0.15 * ((hi - lo) or 1) for v in logs], "fg")
    c.put(x + 6 + len(logs) + 2, 19, f"{cps[0]['loss']:.3f} → {cps[-1]['loss']:.4f}  (log scale)", "muted")
    c.put(x, 20, f"size  {m['weights_bytes_fp32']:,} B → {m['weights_bytes_int8']:,} B   {m['params']} params", "fg")
    c.put(x, 22, "─" * 56, "line")
    c.put(x, 24, "trained", "muted")
    c.put(x + 9, 24, f"ML-Framework {commits.get('ML-Framework', '')}", "hi")
    c.put(x + 9, 25, f"{m['epochs']} epochs · {m['train_ms']:.0f} ms · {m.get('backend', 'scalar')}", "muted")
    c.put(x, 27, "drawn", "muted")
    c.put(x + 9, 27, f"inventixVM {commits.get('inventixVM', '')}", "hi")
    c.put(x + 9, 28, f"{run['vm']['frames']} frames · {run['vm']['wall_ms']:.0f} ms of guest time", "muted")
    c.put(x, 31, "legend", "muted")
    c.put(x + 9, 31, "o", "blue"); c.put(x + 11, 31, "class 0", "muted")
    c.put(x + 21, 31, "x", "hi"); c.put(x + 23, 31, "class 1", "muted")
    c.put(x + 33, 31, "#", "fg"); c.put(x + 35, 31, "boundary", "muted")
    c.put(x + 46, 31, "@", "amber"); c.put(x + 48, 31, "INT8", "muted")
    c.put(x, 33, "rendered every morning from main · nothing drawn by hand", "dim")
    title = f"inventixVM and ML-Framework, {run['date_label']}: {flips} of 4,096 cells change class under INT8"
    return c.svg(title, f"Seed {run['seed']}, FP32 {m['fp32_test_acc'] * 100:.1f}%, INT8 {m['int8_test_acc'] * 100:.1f}%.")


# --- 2. the monitor ----------------------------------------------------------------------------

REPOS = [("inventixVM", "C"), ("ML-Framework", "C"), ("inventixdb", "C"), ("exam-system", "Rust"),
         ("404-debug", "Python"), ("toralizer", "C")]
PRIVATE = ["DermAI", "hidayah", "pos", "blushene", "ride", "inventix-web"]


def monitor_panel(data, theme):
    cols, rows = 133, 30
    c = Canvas(cols, rows, theme)
    stats = data.get("stats") or {}
    when = data.get("day", "")
    c.box(0, 0, cols, rows, "monitor", f"as of {when}")
    c.put(3, 2, f"{'repo':<15}{'lang':<8}{'ci':<4}{'12 weeks':<15}{'last commit'}", "muted")
    for i, (name, lang) in enumerate(REPOS):
        info = data.get("repos", {}).get(name) or {}
        act = info.get("activity") or {}
        y = 4 + i
        c.put(3, y, name, "hi", weight="600")
        c.put(18, y, (info.get("language") or lang)[:7], "muted")
        ci = info.get("ci")
        c.put(26, y, "●" if ci == "success" else ("✕" if ci == "failure" else "○"),
              "green" if ci == "success" else ("red" if ci == "failure" else "dim"))
        weekly = act.get("weekly") or [0] * 12
        c.spark(30, y, weekly, "fg", "amber")
        last = act.get("last") or "-"
        c.put(45, y, last if len(last) <= 84 else last[:83] + "…", "fg")
    c.put(3, 11, f"+ {len(PRIVATE)} private   " + " · ".join(PRIVATE), "dim")

    # Lower band: three columns
    c.rule(0, 13, cols, "├", "┤", [(2, "github · 12 months", "l"), (46, "languages", "l"), (90, "this week", "l")])
    for r in range(14, rows - 1):
        c.put(44, r, "│", "line")
        c.put(88, r, "│", "line")

    if stats:
        c.put(3, 15, f"{stats['contributions']:,}", "hi", weight="700")
        c.put(3 + len(f"{stats['contributions']:,}") + 1, 15, "contributions", "muted")
        c.put(3, 16, f"{stats['prs_merged']}", "hi", weight="700")
        c.put(3 + len(str(stats['prs_merged'])) + 1, 16, "public pull requests merged", "muted")
        c.put(3, 17, f"{stats['longest_streak']} days", "hi", weight="700")
        c.put(3 + len(f"{stats['longest_streak']} days") + 1, 17, "longest streak", "muted")
        c.put(3, 18, f"{stats['stars']}", "hi", weight="700")
        c.put(3 + len(str(stats['stars'])) + 1, 18, "stars", "muted")
        c.spark(3, 20, stats["weekly"], "fg", "amber", rows=6)
        c.put(3, 27, "26 weeks · this week in amber", "dim")
        for i, lang in enumerate(stats["languages"][:6]):
            y = 15 + i * 2
            c.put(47, y, f"{lang['name'][:10]:<11}", "fg")
            c.hbar(58, y, 20, lang["share"], "fg")
            c.put(80, y, f"{lang['share'] * 100:3.0f}%", "fg")
        c.put(47, 27, "source bytes, notebooks excluded", "dim")

    week = data.get("week")
    if week:
        s = datetime.date.fromisoformat(week["start"])
        c.put(91, 15, f"{week['label']} · {s:%d %b}", "hi", weight="600")
        y = 17
        for repo in week["repos"]:
            ms = repo.get("milestone")
            if repo["public"] and ms:
                frac = ms["closed"] / ms["total"] if ms["total"] else 0
                c.put(91, y, f"{repo['name'][:16]:<17}{ms['closed']}/{ms['total']}", "fg")
                c.hbar(91, y + 1, 30, frac, "green" if frac == 1 else "amber")
                for j, issue in enumerate([i for i in ms["issues"] if i["state"] == "open"][:2]):
                    title = issue["title"] if len(issue["title"]) <= 36 else issue["title"][:35] + "…"
                    c.put(91, y + 2 + j, f"#{issue['number']} {title}", "muted")
                y += 5
            else:
                c.put(91, y, f"{repo['name'][:16]:<17}private", "fg")
                y += 2
    return c.svg("Monitor", "Public repositories with CI status, 12 weeks of commits and the latest commit; "
                 "GitHub totals, languages and this week's roadmap.")


# --- 3. try it ---------------------------------------------------------------------------------

def try_panel(data, theme):
    cols, rows = 133, 11
    c = Canvas(cols, rows, theme)
    seeds = data.get("seeds") or {"total": 0, "recent": []}
    c.box(0, 0, cols, rows, "try it", f"{seeds['total']} visitor run{'s' if seeds['total'] != 1 else ''}")
    c.put(3, 2, "$", "green")
    c.put(5, 2, "inventix train --seed", "hi", weight="600")
    # The cursor types a few example seeds, then waits.
    examples = ["42", "2026", "7", "31337"]
    per, total = 2.2, 2.2 * len(examples)
    col = 27
    for i, ex in enumerate(examples):
        for k in range(1, len(ex) + 1):
            a = i * per + k * 0.18
            b = (i + 1) * per - 0.25
            name = f"s{i}_{k}"
            c.css.append(windows_css(name, [(a, b)], total, 1 if i == 0 and k == len(ex) else 0))
            c.raw(f'<g class="{name}">')
            c.put(col + k - 1, 2, ex[k - 1], "amber")
            c.raw("</g>")
    c.css.append("@keyframes blink{0%,49%{opacity:1}50%,100%{opacity:0}}.cur{animation:blink 1s steps(1) infinite}")
    for i, ex in enumerate(examples):
        c.css.append(windows_css(f"c{i}", [(i * per, (i + 1) * per)], total, 1 if i == 0 else 0))
        c.raw(f'<g class="c{i}"><g class="cur">')
        c.put(col + len(ex), 2, "▌", "amber")
        c.raw("</g></g>")
    c.put(3, 4, "Open an issue with any number. ML-Framework trains on your seed, inventixVM draws it,", "fg")
    c.put(3, 5, "and the picture comes back as a comment in about a minute.", "fg")
    c.put(3, 7, "click to open the form  →", "amber", weight="600")
    if seeds["recent"]:
        line = "   ".join(f"@{r['user']} {r['seed']} → {r['flips']} flipped" for r in seeds["recent"][:3])
        c.put(3, 8, "recent  " + line, "muted")
    else:
        c.put(3, 8, "no visitor runs yet. yours would be the first.", "dim")
    return c.svg("Train it with your seed", "Open an issue with a seed and get your own run back.")
