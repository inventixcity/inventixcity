"""Shared look for every panel: tokens, chrome and small primitives.

Each panel is an SVG served through GitHub's image proxy, so everything is inline: no fonts,
no scripts, CSS animation only, and a still final state for reduced motion.
"""

MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

THEMES = {
    "dark": {
        "panel": "#0f141b", "edge": "#262d37", "rule": "#1d232c", "fg": "#e6edf3",
        "muted": "#8b949e", "faint": "#3a424d", "chip": "#161c24", "ok": "#3fb950",
        "warn": "#d29922", "bad": "#f85149", "accent": "#ffb600", "accent_text": "#ffb600",
        "screen": "#05070a",
    },
    "light": {
        "panel": "#f6f8fa", "edge": "#d1d9e0", "rule": "#e4e8ec", "fg": "#1f2328",
        "muted": "#59636e", "faint": "#c4ccd4", "chip": "#eaeef2", "ok": "#1a7f37",
        "warn": "#9a6700", "bad": "#d1242f", "accent": "#ffb600", "accent_text": "#9a6700",
        "screen": "#05070a",
    },
}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def document(w, h, title, desc, css, body):
    base = (f".m{{font-family:{MONO}}}.s{{font-family:{SANS}}}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d">'
            f'<title id="t">{esc(title)}</title><desc id="d">{esc(desc)}</desc>'
            f"<style>{base}{css}</style>{body}</svg>")


def panel(t, x, y, w, h, label, status=None, status_tone="ok"):
    """Rounded panel with a header strip: LABEL on the left, a status dot and text on the right."""
    out = [f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="14" '
           f'fill="{t["panel"]}" stroke="{t["edge"]}"/>',
           f'<text class="m" x="{x + 20}" y="{y + 27}" font-size="11" letter-spacing=".14em" '
           f'fill="{t["muted"]}">{esc(label.upper())}</text>',
           f'<line x1="{x + 1}" y1="{y + 42.5}" x2="{x + w - 1}" y2="{y + 42.5}" stroke="{t["rule"]}"/>']
    if status:
        tw = len(status) * 6.6
        cx = x + w - 20 - tw - 12
        out.append(f'<circle cx="{cx:.1f}" cy="{y + 23}" r="3.5" fill="{t[status_tone]}"/>')
        out.append(f'<text class="m" x="{x + w - 20}" y="{y + 27}" font-size="11" text-anchor="end" '
                   f'fill="{t["muted"]}">{esc(status)}</text>')
    return "".join(out)


def chips(t, x, y, labels, size=11):
    """Small rounded labels in a row; returns markup and the x after the last chip."""
    out = []
    for label in labels:
        w = len(label) * size * 0.62 + 16
        out.append(f'<rect x="{x}" y="{y - size - 4}" width="{w:.1f}" height="{size + 10}" rx="{(size + 10) / 2}" '
                   f'fill="{t["chip"]}" stroke="{t["edge"]}"/>'
                   f'<text class="m" x="{x + w / 2:.1f}" y="{y + 1}" font-size="{size}" text-anchor="middle" '
                   f'fill="{t["muted"]}">{esc(label)}</text>')
        x += w + 6
    return "".join(out), x


def text(t, x, y, s, size=13, tone="fg", family="s", weight=None, anchor=None, extra=""):
    attrs = f' font-weight="{weight}"' if weight else ""
    attrs += f' text-anchor="{anchor}"' if anchor else ""
    fill = t[tone] if tone in t else tone
    return (f'<text class="{family}" x="{x}" y="{y}" font-size="{size}" fill="{fill}"{attrs}{extra}>'
            f"{esc(s)}</text>")


def human(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 10_000:
        return f"{n / 1000:.0f}k"
    return f"{n:,}"


def size(n):
    return f"{n / 1024:.1f} KB" if n >= 1024 else f"{n} B"
