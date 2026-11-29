"""Project tiles, the this-week strip and the private-work panel.

Every tile is 440 x 270 and shows something its repository actually does or measured today.
Inputs come from run.json (today's pipeline) and data.json (collect.py).
"""
import datetime
import math

from ui import THEMES, chips, document, esc, human, panel, size, text

W, H = 440, 270


def ci_status(data, repo):
    ci = (data.get("repos", {}).get(repo) or {}).get("ci")
    return {"success": ("ci passing", "ok"), "failure": ("ci failing", "bad"),
            "none": ("no ci yet", "faint")}.get(ci, ("ci unknown", "faint"))


def frame(t, label, status, title, sub, stack):
    tone = status[1]
    out = [panel(t, 0, 0, W, H, label, status[0], tone),
           text(t, 20, 76, title, 20, weight=600),
           text(t, 20, 98, sub, 13, "muted")]
    c, _ = chips(t, 20, 250, stack)
    out.append(c)
    return "".join(out)


# --- inventixVM ---------------------------------------------------------------------------------

def vm_listing(source, start="cell:", lines=7):
    rows, on = [], False
    for raw in source.splitlines():
        line = raw.split(";")[0].rstrip()
        if line.strip() == start:
            on = True
        if on and line.strip():
            rows.append(line.replace("    ", "  "))
        if len(rows) == lines:
            break
    return rows


def tile_vm(run, data, source, theme):
    t = THEMES[theme]
    rows = vm_listing(source)
    n = len(rows)
    step = 0.55
    total = step * n
    css = [f"@keyframes pc{{{''.join(f'{i / n * 100:.2f}%{{transform:translateY({i * 17}px)}}' for i in range(n))}100%{{transform:translateY({(n - 1) * 17}px)}}}}",
           f".pc{{animation:pc {total:.2f}s steps(1,end) infinite}}"]
    body = [frame(t, "inventixVM", ci_status(data, "inventixVM"), "16-bit virtual machine",
                  "Assembler, MMU, JIT and a framebuffer, in C.", ["C", "x86-64 JIT", "headless"])]
    y0 = 122
    body.append(f'<g class="pc"><rect x="16" y="{y0 - 12}" width="232" height="17" rx="3" fill="{t["accent"]}" opacity=".14"/>'
                f'<rect x="16" y="{y0 - 12}" width="2" height="17" fill="{t["accent"]}"/></g>')
    for i, row in enumerate(rows):
        body.append(text(t, 26, y0 + i * 17, f"{i + 1:>2}", 11, "faint", "m"))
        body.append(text(t, 48, y0 + i * 17, row, 11.5, "fg" if i else "muted", "m", extra=' xml:space="preserve"'))
    vm = run["vm"]
    body.append(text(t, 270, 150, human(vm["instructions"]), 34, weight=600))
    body.append(text(t, 270, 172, "guest instructions today", 11.5, "muted", "m"))
    body.append(text(t, 270, 200, f"{vm['frames']} frames · {vm['wall_ms']:.0f} ms", 12, "muted", "m"))
    body.append(text(t, 270, 218, "examples/field.asm", 12, "muted", "m"))
    return document(W, H, "inventixVM", f"inventixVM ran {vm['instructions']:,} guest instructions today.",
                    "".join(css), "".join(body))


# --- ML-Framework -------------------------------------------------------------------------------

def tile_ml(run, data, theme):
    t = THEMES[theme]
    m = run["metrics"]
    losses = [math.log10(max(c["loss"], 1e-12)) for c in run["checkpoints"]]
    lo, hi = min(losses), max(losses)
    x0, y0, w, h = 22, 124, 220, 84
    pts = [(x0 + w * i / (len(losses) - 1), y0 + h - (l - lo) / ((hi - lo) or 1) * h) for i, l in enumerate(losses)]
    length = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
    css = (f"@keyframes draw{{0%{{stroke-dashoffset:{length:.0f}}}60%,100%{{stroke-dashoffset:0}}}}"
           f".loss{{stroke-dasharray:{length:.0f};animation:draw 4s ease-out infinite}}")
    body = [frame(t, "ML-Framework", ci_status(data, "ML-Framework"), "ML runtime in C11",
                  "Autograd, SIMD GEMM and INT8, no dependencies.", ["C11", "AVX2 / NEON", "INT8"]),
            f'<line x1="{x0}" y1="{y0 + h + .5}" x2="{x0 + w}" y2="{y0 + h + .5}" stroke="{t["rule"]}"/>',
            f'<polyline class="loss" points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="none" '
            f'stroke="{t["fg"]}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"/>',
            text(t, x0, y0 + h + 18, f"loss {run['checkpoints'][0]['loss']:.3f} → {run['checkpoints'][-1]['loss']:.4f}, log scale", 11, "muted", "m")]
    body.append(text(t, 270, 150, f"{m['params']}", 34, weight=600))
    body.append(text(t, 270, 172, "parameters trained today", 11.5, "muted", "m"))
    body.append(text(t, 270, 200, f"{size(m['weights_bytes_fp32'])} → {size(m['weights_bytes_int8'])}", 12, "muted", "m"))
    body.append(text(t, 270, 218, f"{m['train_ms']:.0f} ms on {m.get('backend', 'scalar')}", 12, "muted", "m"))
    return document(W, H, "ML-Framework", f"ML-Framework trained a {m['params']}-parameter model today.",
                    css, "".join(body))


# --- inventixdb ---------------------------------------------------------------------------------

def tile_db(data, theme):
    t = THEMES[theme]
    fixed = data.get("db_split") == "closed"
    body = [frame(t, "inventixdb", ci_status(data, "inventixdb"), "SQL and document database",
                  "B+ tree pager, MVCC, its own query language.", ["C", "B+ tree", "MVCC"])]
    css = []
    if not fixed:
        # One 4 KB leaf holds seven 516-byte rows; the eighth insert is dropped until #1 lands.
        x, y, cw = 22, 128, 46
        for i in range(8):
            last = i == 7
            css.append(f"@keyframes s{i}{{0%,{i * 9}%{{opacity:0}}{i * 9 + 3}%,100%{{opacity:1}}}}"
                       f".s{i}{{animation:s{i} 6s linear infinite}}")
            fill = "none" if last else t["faint"]
            stroke = t["accent"] if last else t["edge"]
            dash = ' stroke-dasharray="4 3"' if last else ""
            body.append(f'<g class="s{i}"><rect x="{x + i * (cw + 4)}" y="{y}" width="{cw}" height="38" rx="5" '
                        f'fill="{fill}" stroke="{stroke}"{dash}/>'
                        + text(t, x + i * (cw + 4) + cw / 2, y + 24, str(i + 1), 13, "accent_text" if last else "fg", "m", anchor="middle")
                        + "</g>")
        body.append(text(t, 22, 194, "One 4 KB leaf fits 7 rows. Row 8 is dropped today;", 12.5, "muted"))
        body.append(text(t, 22, 213, "leaf splits land in #1.", 12.5, "muted"))
    else:
        body.append(f'<rect x="170" y="116" width="100" height="30" rx="5" fill="{t["faint"]}" stroke="{t["edge"]}"/>')
        body.append(text(t, 220, 136, "root", 12, "fg", "m", anchor="middle"))
        for k, x in enumerate((40, 240)):
            body.append(f'<line x1="220" y1="146" x2="{x + 80}" y2="168" stroke="{t["edge"]}"/>')
            for i in range(4):
                body.append(f'<rect x="{x + i * 40}" y="168" width="36" height="30" rx="4" fill="{t["faint"]}" stroke="{t["edge"]}"/>')
                body.append(text(t, x + i * 40 + 18, 188, str(k * 4 + i + 1), 12, "fg", "m", anchor="middle"))
        body.append(text(t, 22, 220, "Leaves split instead of dropping row 8 (#1).", 12.5, "muted"))
    return document(W, H, "inventixdb", "inventixdb B+ tree leaf state.", "".join(css), "".join(body))


# --- exam-system --------------------------------------------------------------------------------

def tile_exam(data, theme):
    t = THEMES[theme]
    h = data.get("exam_health") or {}
    up = h.get("status") == 200
    status = (f"api {h['ms']} ms", "ok") if up else ("api asleep", "warn")
    r, cx, cy = 40, 70, 168
    circ = 2 * math.pi * r
    css = (f"@keyframes clock{{0%{{stroke-dashoffset:0}}100%{{stroke-dashoffset:{circ:.1f}}}}}"
           f".clock{{stroke-dasharray:{circ:.1f};transform-box:fill-box;transform-origin:center;"
           f"transform:rotate(-90deg);animation:clock 8s linear infinite}}")
    body = [frame(t, "exam-system", status, "Invigil, online exams",
                  "Server-owned clock. Answers survive a dropped line.", ["Rust", "Axum", "Postgres", "Next.js"]),
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["rule"]}" stroke-width="6"/>',
            f'<circle class="clock" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["fg"]}" stroke-width="6" stroke-linecap="round"/>',
            text(t, cx, cy + 5, "server", 11, "muted", "m", anchor="middle")]
    lines = (["The deadline is fixed at start and never pauses.",
              "Answers are journaled on the device before sync.",
              "Heartbeats return HMAC-signed leases."])
    for i, line in enumerate(lines):
        body.append(text(t, 134, 148 + i * 21, line, 12.5, "muted"))
    if up:
        body.append(text(t, 134, 214, f"/healthz answered {h['status']} in {h['ms']} ms this morning", 11.5, "muted", "m"))
    return document(W, H, "exam-system", "Invigil exam platform status.", css, "".join(body))


# --- 404-debug ----------------------------------------------------------------------------------

def tile_404(data, theme):
    t = THEMES[theme]
    css = ("@keyframes a{0%,10%{opacity:0}18%,100%{opacity:1}}@keyframes b{0%,35%{opacity:0}45%,100%{opacity:1}}"
           ".a{animation:a 7s linear infinite}.b{animation:b 7s linear infinite}")
    body = [frame(t, "404-debug", ci_status(data, "404-debug"), "Error explainer CLI",
                  "Runs your program and explains the traceback.", ["Python", "CLI", "5 LLM providers"]),
            text(t, 22, 128, "$ debug404 run app.py", 12, "muted", "m")]
    trace = (text(t, 22, 150, "KeyError: 'user'", 12.5, "bad", "m")
             + text(t, 22, 168, "  app.py, line 14, in dashboard", 11.5, "muted", "m", extra=' xml:space="preserve"'))
    body.append(f'<g class="a">{trace}</g>')
    answer = (f'<rect x="18" y="180" width="404" height="44" rx="6" fill="{t["chip"]}" stroke="{t["edge"]}"/>'
              + text(t, 30, 199, "The session has no 'user' yet: dashboard() reads it", 12.5)
              + text(t, 30, 216, "before login() sets it. Use session.get('user').", 12.5))
    body.append(f'<g class="b">{answer}</g>')
    return document(W, H, "404-debug", "404-debug example: a traceback and its explanation.", css, "".join(body))


# --- toralizer ----------------------------------------------------------------------------------

def tile_tor(data, theme):
    t = THEMES[theme]
    nodes = [(36, "app"), (118, "connect()"), (206, "SOCKS4"), (286, "relay"), (338, "relay"), (390, "relay")]
    y = 158
    path = f"M{nodes[0][0]} {y} L{nodes[-1][0]} {y}"
    css = ("@keyframes hop{0%{transform:translateX(0);opacity:0}6%{opacity:1}94%{opacity:1}100%{transform:translateX(354px);opacity:0}}"
           ".p{animation:hop 3.2s linear infinite}.p2{animation-delay:-1.07s}.p3{animation-delay:-2.13s}")
    body = [frame(t, "toralizer", ci_status(data, "toralizer"), "Any program through Tor",
                  "An LD_PRELOAD hook on connect() speaking SOCKS4.", ["C", "LD_PRELOAD", "SOCKS4"]),
            f'<path d="{path}" stroke="{t["edge"]}" stroke-width="2"/>']
    for x, label in nodes:
        relay = label == "relay"
        body.append(f'<circle cx="{x}" cy="{y}" r="{6 if relay else 8}" fill="{t["panel"]}" stroke="{t["muted"] if relay else t["fg"]}" stroke-width="2"/>')
        body.append(text(t, x, y + (26 if relay else -16), label, 11, "muted", "m", anchor="middle"))
    for k in ("", " p2", " p3"):
        body.append(f'<circle class="p{k}" cx="{nodes[0][0]}" cy="{y}" r="3" fill="{t["accent"]}"/>')
    body.append(text(t, 22, 214, "No changes to the program: preload it and connect as usual.", 12.5, "muted"))
    return document(W, H, "toralizer", "toralizer routes a program's TCP through Tor.", css, "".join(body))


# --- this week ----------------------------------------------------------------------------------

def strip_week(data, theme):
    t = THEMES[theme]
    w, h = 880, 196
    week = data.get("week")
    if not week:
        return document(w, 60, "This week", "No rotation this week.", "", panel(t, 0, 0, w, 60, "this week"))
    s, e = (datetime.date.fromisoformat(week[k]) for k in ("start", "end"))
    label = f"this week · {week['label']} · {s:%d %b} – {e:%d %b}"
    body = [panel(t, 0, 0, w, h, label, "live from GitHub", "ok")]
    css = []
    for col, repo in enumerate(week["repos"]):
        x = 20 + col * 440
        body.append(text(t, x, 76, repo["name"], 17, weight=600))
        ms = repo.get("milestone")
        if not repo["public"]:
            body.append(text(t, x, 100, "private repository", 12, "muted", "m"))
            continue
        if not ms:
            body.append(text(t, x, 100, "no milestone", 12, "muted", "m"))
            continue
        frac = ms["closed"] / ms["total"] if ms["total"] else 0
        bw = 400
        css.append(f"@keyframes g{col}{{0%{{transform:scaleX(0)}}40%,100%{{transform:scaleX(1)}}}}"
                   f".g{col}{{transform-box:fill-box;transform-origin:left;animation:g{col} 5s ease-out infinite}}")
        body.append(f'<rect x="{x}" y="88" width="{bw}" height="6" rx="3" fill="{t["rule"]}"/>')
        if frac:
            body.append(f'<rect class="g{col}" x="{x}" y="88" width="{bw * frac:.1f}" height="6" rx="3" fill="{t["ok"]}"/>')
        body.append(text(t, x, 112, f"{ms['closed']} of {ms['total']} issues closed", 11.5, "muted", "m"))
        for i, issue in enumerate(ms["issues"][:3]):
            done = issue["state"] == "closed"
            yy = 140 + i * 20
            body.append(f'<circle cx="{x + 5}" cy="{yy - 4}" r="4.5" fill="{t["ok"] if done else "none"}" stroke="{t["ok"] if done else t["muted"]}"/>')
            title = issue["title"] if len(issue["title"]) <= 52 else issue["title"][:51] + "…"
            body.append(text(t, x + 18, yy, f"#{issue['number']} {title}", 12.5, "muted" if done else "fg"))
    return document(w, h, "This week", label, "".join(css), "".join(body))


# --- private work -------------------------------------------------------------------------------

def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for wd in words:
        if len(cur) + len(wd) + 1 > n:
            lines.append(cur)
            cur = wd
        else:
            cur = f"{cur} {wd}".strip()
    return lines + [cur] if cur else lines


def panel_private(projects, theme):
    t = THEMES[theme]
    cols, cw, ch = 3, 280, 128
    rows = math.ceil(len(projects) / cols)
    w, h = 880, 56 + rows * ch + 8
    body = [panel(t, 0, 0, w, h, "private work", f"{len(projects)} repositories", "faint")]
    for i, p in enumerate(projects):
        x, y = 20 + (i % cols) * (cw + 10), 58 + (i // cols) * ch
        body.append(text(t, x, y + 22, p["name"], 15.5, weight=600))
        for k, line in enumerate(wrap(p["line"], 40)[:3]):
            body.append(text(t, x, y + 44 + k * 18, line, 12.5, "muted"))
        c, _ = chips(t, x, y + 112, p["stack"][:3], 10.5)
        body.append(c)
    return document(w, h, "Private work", "; ".join(f"{p['name']}: {p['line']}" for p in projects), "", "".join(body))
