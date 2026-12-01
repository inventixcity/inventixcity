"""Activity and try-it panels in the same style as the hero: sans type, thumbnails, real figures."""
import datetime

from brand import data_uri, png_uri, svg
from ui import THEMES, esc, text

REPOS = [("inventixVM", "C"), ("ML-Framework", "C"), ("inventixdb", "C"), ("exam-system", "Rust"),
         ("404-debug", "Python"), ("toralizer", "C")]
LANG = {"C": "#555555", "Rust": "#dea584", "Python": "#3572A5", "TypeScript": "#3178c6"}


def clip(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def thumb(name, x, y, s, t, field_png):
    """A 40x40 picture for each repository: real output where there is one, otherwise a small drawing."""
    bg = "#0b0f14"
    cid = f"th-{name}"
    out = [f'<defs><clipPath id="{cid}"><rect x="{x}" y="{y}" width="{s}" height="{s}" rx="9"/></clipPath></defs>',
           f'<g clip-path="url(#{cid})"><rect x="{x}" y="{y}" width="{s}" height="{s}" fill="{bg}"/>']
    if name == "inventixVM":
        out.append(f'<image x="{x}" y="{y}" width="{s}" height="{s}" style="image-rendering:pixelated" xlink:href="{field_png}"/>')
    elif name == "exam-system":
        out.append(f'<image x="{x - 6}" y="{y}" width="{s * 1.6:.0f}" height="{s}" preserveAspectRatio="xMinYMid slice" '
                   f'xlink:href="{data_uri("invigil.jpg")}"/>')
    elif name == "ML-Framework":
        pts = [(0, .1), (.15, .55), (.3, .72), (.45, .8), (.6, .85), (.8, .88), (1, .9)]
        d = " ".join(f"{x + 6 + px * (s - 12):.1f},{y + 6 + py * (s - 12):.1f}" for px, py in pts)
        out.append(f'<polyline points="{d}" fill="none" stroke="#ffb600" stroke-width="2" stroke-linecap="round"/>')
    elif name == "inventixdb":
        cx = x + s / 2
        out.append(f'<rect x="{cx - 7}" y="{y + 7}" width="14" height="8" rx="2" fill="#6db6ff"/>')
        for k in (-1, 1):
            out.append(f'<line x1="{cx}" y1="{y + 15}" x2="{cx + k * 10}" y2="{y + 24}" stroke="#4b5563" stroke-width="1.5"/>'
                       f'<rect x="{cx + k * 10 - 7}" y="{y + 24}" width="14" height="8" rx="2" fill="#c9d1d9"/>')
    elif name == "404-debug":
        out.append(f'<rect x="{x + 7}" y="{y + 9}" width="{s - 14}" height="3" rx="1.5" fill="#f85149"/>')
        for i, wdt in enumerate((20, 14, 22)):
            out.append(f'<rect x="{x + 7}" y="{y + 17 + i * 6}" width="{wdt}" height="2.5" rx="1.2" fill="#7d8590"/>')
    elif name == "toralizer":
        for i in range(4):
            cx = x + 7 + i * (s - 14) / 3
            out.append(f'<circle cx="{cx:.1f}" cy="{y + s / 2}" r="{3.5 if i in (0, 3) else 2.5}" fill="{"#ffb600" if i == 0 else "#a371f7"}"/>')
        out.append(f'<line x1="{x + 7}" y1="{y + s / 2}" x2="{x + s - 7}" y2="{y + s / 2}" stroke="#a371f7" stroke-width="1" opacity=".6"/>')
    out.append("</g>")
    out.append(f'<rect x="{x + .5}" y="{y + .5}" width="{s - 1}" height="{s - 1}" rx="9" fill="none" stroke="{t["edge"]}"/>')
    return "".join(out)


def pill(t, x, y, label, tone):
    w = len(label) * 6.4 + 18
    fill = {"ok": t["ok"], "bad": t["bad"]}.get(tone, t["muted"])
    return (f'<rect x="{x}" y="{y - 13}" width="{w:.0f}" height="20" rx="10" fill="{fill}" fill-opacity=".14" stroke="{fill}" stroke-opacity=".5"/>'
            f'{text(t, x + w / 2, y + 1, label, 11.5, fill, "s", weight=600, anchor="middle")}')


def activity(data, field_png, theme):
    t = THEMES[theme]
    w, h = 880, 476
    st = data.get("stats") or {}
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{t["panel"]}" stroke="{t["edge"]}"/>',
            text(t, 28, 46, "Activity", 21, "fg", "s", weight=650),
            text(t, 28, 68, f"Live from GitHub · updated {data.get('day', '')}", 13, "muted", "s"),
            f'<line x1="562" y1="28" x2="562" y2="{h - 28}" stroke="{t["rule"]}"/>']
    for i, (name, lang) in enumerate(REPOS):
        info = (data.get("repos") or {}).get(name) or {}
        act = info.get("activity") or {}
        y = 96 + i * 56
        body.append(thumb(name, 28, y, 40, t, field_png))
        body.append(text(t, 82, y + 17, name, 15, "fg", "s", weight=600))
        body.append(text(t, 82, y + 36, clip(act.get("last") or "No recent commits", 46), 12.5, "muted", "s"))
        # twelve weeks of commits, oldest first, this week in amber
        weekly = act.get("weekly") or [0] * 12
        top = max(weekly) or 1
        for k, v in enumerate(weekly):
            bh = 3 if not v else 4 + v / top * 22
            fill = t["accent"] if k == len(weekly) - 1 and v else (t["fg"] if v else t["faint"])
            body.append(f'<rect x="{392 + k * 7}" y="{y + 30 - bh:.1f}" width="5" height="{bh:.1f}" rx="1.5" fill="{fill}" opacity="{1 if v else .7}"/>')
        ci = info.get("ci")
        label, tone = {"success": ("passing", "ok"), "failure": ("failing", "bad")}.get(ci, ("no CI yet", "muted"))
        body.append(pill(t, 486, y + 24, label, tone))
    body.append(text(t, 82, 96 + 6 * 56 + 12, "+ 6 private: DermAI, hidayah, pos, blushene, ride, inventix-web", 12.5, "muted", "s"))
    body.append(text(t, 392, 86, "12 weeks", 11.5, "muted", "s"))

    # Right column: figures, languages, this week
    x0 = 590
    if st:
        figs = [(f"{st['contributions']:,}", "contributions"), (f"{st['prs_merged']}", "pull requests merged"),
                (f"{st['longest_streak']} days", "longest streak"), (f"{st['stars']}", "stars")]
        for i, (v, label) in enumerate(figs):
            fx, fy = x0 + (i % 2) * 136, 104 + (i // 2) * 62
            body.append(text(t, fx, fy, v, 26, "fg", "s", weight=650))
            body.append(text(t, fx, fy + 20, label, 12, "muted", "s"))
        body.append(text(t, x0, 250, "Languages", 13, "fg", "s", weight=600))
        bx, bw = x0, 262
        for lang in st["languages"]:
            seg = bw * lang["share"]
            body.append(f'<rect x="{bx:.1f}" y="262" width="{max(seg - 2, 1.5):.1f}" height="8" rx="2" fill="{esc(lang["color"] or t["muted"])}"/>')
            bx += seg
        for i, lang in enumerate(st["languages"][:6]):
            lx, ly = x0 + (i % 2) * 136, 292 + (i // 2) * 20
            body.append(f'<circle cx="{lx + 4}" cy="{ly - 4}" r="4" fill="{esc(lang["color"] or t["muted"])}"/>')
            body.append(text(t, lx + 14, ly, f"{lang['name']}", 12.5, "fg", "s"))
            body.append(text(t, lx + 120, ly, f"{lang['share'] * 100:.0f}%", 12.5, "muted", "s", anchor="end"))
    week = data.get("week")
    if week:
        s = datetime.date.fromisoformat(week["start"])
        body.append(text(t, x0, 372, f"This week · {week['label']} from {s:%d %b}", 13, "fg", "s", weight=600))
        for i, repo in enumerate(week["repos"][:2]):
            ms = repo.get("milestone") or {}
            yy = 398 + i * 30
            done, total = ms.get("closed", 0), ms.get("total", 0)
            body.append(text(t, x0, yy, repo["name"], 12.5, "fg", "s"))
            body.append(text(t, x0 + 262, yy, f"{done}/{total}" if repo["public"] else "private", 12.5, "muted", "s", anchor="end"))
            body.append(f'<rect x="{x0}" y="{yy + 7}" width="262" height="5" rx="2.5" fill="{t["rule"]}"/>')
            if total:
                body.append(f'<rect x="{x0}" y="{yy + 7}" width="{262 * done / total:.1f}" height="5" rx="2.5" fill="{t["ok"] if done == total else t["accent"]}"/>')
    return svg(w, h, "Activity", "Public repositories with their latest change, twelve weeks of commits and CI; "
               "GitHub totals, languages and this week's roadmap.", "", "".join(body))


def try_it(data, int8_png, theme):
    t = THEMES[theme]
    w, h = 880, 152
    sd = data.get("seeds") or {"total": 0, "recent": []}
    css = ("@keyframes nudge{0%,70%,100%{transform:translateX(0)}82%{transform:translateX(4px)}}"
           ".arrow{animation:nudge 2.6s ease-in-out infinite}")
    body = [f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{t["panel"]}" stroke="{t["edge"]}"/>',
            '<defs><clipPath id="pv"><rect x="24" y="20" width="112" height="112" rx="10"/></clipPath></defs>',
            f'<image x="24" y="20" width="112" height="112" clip-path="url(#pv)" style="image-rendering:pixelated" xlink:href="{int8_png}"/>',
            f'<rect x="24.5" y="20.5" width="111" height="111" rx="10" fill="none" stroke="{t["edge"]}"/>',
            text(t, 160, 52, "Train it with your own seed", 20, "fg", "s", weight=650),
            text(t, 160, 76, "Open an issue with any number. ML-Framework trains on it,", 13.5, "muted", "s"),
            text(t, 160, 95, "inventixVM draws it, and your picture comes back in a minute.", 13.5, "muted", "s"),
            f'<rect x="160" y="108" width="176" height="30" rx="15" fill="{t["accent"]}"/>',
            text(t, 236, 128, "Open a seed issue", 13, "#0d1117", "s", weight=650, anchor="middle"),
            f'<g class="arrow">{text(t, 316, 128, "→", 14, "#0d1117", "s", weight=700, anchor="middle")}</g>']
    x0 = 620
    body.append(f'<line x1="{x0 - 20}" y1="28" x2="{x0 - 20}" y2="{h - 28}" stroke="{t["rule"]}"/>')
    if sd["recent"]:
        body.append(text(t, x0, 46, "Latest visitor runs", 12.5, "fg", "s", weight=600))
        for i, r in enumerate(sd["recent"][:4]):
            y = 70 + i * 20
            body.append(text(t, x0, y, f"@{clip(r['user'], 16)}", 12.5, "fg", "s"))
            body.append(text(t, x0 + 216, y, f"seed {r['seed']} · {r['flips']} flipped", 12.5, "muted", "s", anchor="end"))
    else:
        body.append(text(t, x0, 70, "No visitor runs yet.", 13, "muted", "s"))
        body.append(text(t, x0, 90, "Yours would be the first.", 13, "muted", "s"))
    return svg(w, h, "Train it with your own seed", "Open an issue with a seed and get your own run back.", css, "".join(body))
