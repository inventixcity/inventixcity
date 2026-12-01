"""The hero and the three project cards: real images, set in the same panel style.

Static screenshots live in render/assets. The field image is today's real inventixVM framebuffer,
upscaled with nearest-neighbour so every VM pixel stays square.
"""
import base64
import os
import re

from ui import SANS, MONO, THEMES, chips, esc, text

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def data_uri(name):
    with open(os.path.join(ASSETS, name), "rb") as f:
        kind = "png" if name.endswith(".png") else "jpeg"
        return f"data:image/{kind};base64," + base64.b64encode(f.read()).decode()


def png_uri(png):
    return "data:image/png;base64," + base64.b64encode(png).decode()


def wrap(s, n):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > n:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    return lines + ([cur] if cur else [])


def svg(w, h, title, desc, css, body):
    base = (f".s{{font-family:{SANS}}}.m{{font-family:{MONO}}}"
            "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" '
            f'height="{h}" viewBox="0 0 {w} {h}" role="img" aria-labelledby="t d"><title id="t">{esc(title)}</title>'
            f'<desc id="d">{esc(desc)}</desc><style>{base}{css}</style>{body}</svg>')


# --- hero ---------------------------------------------------------------------------------------

def hero(run, frames, int8_raw, frame_png, theme):
    t = THEMES[theme]
    w, h = 880, 330
    m = run["metrics"]
    flips = m["grid_flips"]
    fx, fy, fs = 584, 24, 256  # 64 VM pixels at 4x
    final_fp32, int8 = png_uri(frame_png(frames[-1], 4)), png_uri(frame_png(int8_raw, 4))
    # Reveal the screen row by row the way field.asm writes VRAM, then toggle FP32/INT8 twice and
    # hold INT8, where the amber cells mark the flips.
    total = 9.0
    rows = "".join(f"{i / 64 * 100:.3f}%{{transform:translateY({i * 4}px)}}" for i in range(65))
    css = (f"@keyframes raster{{{rows}}}"
           f".cover{{transform:translateY({fs}px);animation:raster 1.6s steps(1,end) 1 both}}"
           "@keyframes flip{0%,30%{opacity:0}30.1%,40%{opacity:1}40.1%,50%{opacity:0}50.1%,60%{opacity:1}"
           "60.1%,70%{opacity:0}70.1%,100%{opacity:1}}"
           f".q{{opacity:1;animation:flip {total}s linear infinite}}")
    flip_text = f"{flips} cell{'s' if flips != 1 else ''}" if flips else "no cell"
    body = [
        f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="16" fill="{t["panel"]}" stroke="{t["edge"]}"/>',
        '<defs><clipPath id="mk"><rect x="40" y="36" width="40" height="40" rx="9"/></clipPath>'
        f'<clipPath id="sc"><rect x="{fx}" y="{fy}" width="{fs}" height="{fs}" rx="10"/></clipPath></defs>',
        f'<image x="40" y="36" width="40" height="40" clip-path="url(#mk)" xlink:href="{data_uri("mark.png")}"/>',
        text(t, 94, 52, "INVENTIX", 11, "muted", "m", extra=' letter-spacing=".18em"'),
        text(t, 94, 70, "github.com/inventixcity", 12, "muted", "m"),
        text(t, 38, 140, "Umer Fraz Ahmed", 40, "fg", "s", weight=650, extra=' letter-spacing="-.01em"'),
        text(t, 40, 172, "Systems engineer · CS at COMSATS University Lahore", 16.5, "muted", "s"),
        text(t, 40, 214, "I build the layers underneath, a virtual machine, a database and an ML", 15, "fg", "s"),
        text(t, 40, 235, "runtime in C, and the products on top of them in Rust, TypeScript and Flutter.", 15, "fg", "s"),
    ]
    c, _ = chips(t, 40, 284, ["C", "Rust", "TypeScript", "Flutter", "Python"], 11.5)
    body.append(c)
    body.append(f'<g clip-path="url(#sc)"><rect x="{fx}" y="{fy}" width="{fs}" height="{fs}" fill="{t["screen"]}"/>'
                f'<image x="{fx}" y="{fy}" width="{fs}" height="{fs}" xlink:href="{final_fp32}"/>'
                f'<image class="q" x="{fx}" y="{fy}" width="{fs}" height="{fs}" xlink:href="{int8}"/>'
                f'<g class="cover"><rect x="{fx}" y="{fy}" width="{fs}" height="{fs}" fill="{t["screen"]}"/></g></g>')
    body.append(f'<rect x="{fx + .5}" y="{fy + .5}" width="{fs - 1}" height="{fs - 1}" rx="10" fill="none" stroke="{t["edge"]}"/>')
    body.append(text(t, fx, fy + fs + 26, f"seed {run['seed']}: {flip_text} flipped by INT8", 12.5, "accent_text", "m", weight=600))
    body.append(text(t, fx, fy + fs + 44, "trained by ML-Framework · drawn by inventixVM", 11.5, "muted", "m"))
    title = f"Umer Fraz Ahmed: systems engineer. Seed {run['seed']}: {flip_text} flipped by INT8."
    return svg(w, h, title, "Name, role and a live classifier field drawn by inventixVM.", css, "".join(body))


# --- cards --------------------------------------------------------------------------------------

CW, CH = 286, 300
IMG = (12, 12, 262, 164)


def card(theme, image_markup, title, line, stack):
    t = THEMES[theme]
    x, y, iw, ih = IMG
    body = [f'<rect x=".5" y=".5" width="{CW - 1}" height="{CH - 1}" rx="14" fill="{t["panel"]}" stroke="{t["edge"]}"/>',
            f'<defs><clipPath id="im"><rect x="{x}" y="{y}" width="{iw}" height="{ih}" rx="8"/></clipPath></defs>',
            f'<g clip-path="url(#im)">{image_markup}</g>',
            f'<rect x="{x + .5}" y="{y + .5}" width="{iw - 1}" height="{ih - 1}" rx="8" fill="none" stroke="{t["edge"]}"/>',
            text(t, 16, 204, title, 17, "fg", "s", weight=600)]
    for i, l in enumerate(wrap(line, 40)[:3]):
        body.append(text(t, 16, 226 + i * 18, l, 12.5, "muted", "s"))
    c, _ = chips(t, 16, 284, stack, 10.5)
    body.append(c)
    return svg(CW, CH, title, line, "", "".join(body))


def photo(name):
    x, y, iw, ih = IMG
    return (f'<image x="{x}" y="{y}" width="{iw}" height="{ih}" preserveAspectRatio="xMidYMid slice" '
            f'xlink:href="{data_uri(name)}"/>')


def card_invigil(theme):
    return card(theme, photo("invigil.jpg"), "Invigil",
                "Online exams in Rust and Next.js. The server owns the clock and answers survive a dropped connection.",
                ["Rust", "Axum", "Next.js"])


def card_hidayah(theme):
    return card(theme, photo("hidayah.jpg"), "hidayah",
                "A prayer companion that works with no signal: alarms that ring, the Qur'an with recitation and Urdu.",
                ["Flutter", "Android", "offline"])


ASM_COLOURS = {"label": "#ffb600", "op": "#6db6ff", "num": "#c9a0ff", "plain": "#c9d1d9", "comment": "#6e7681"}


def asm_lines(source, start="cell:", count=8):
    out, on = [], False
    for raw in source.splitlines():
        line = raw.split(";")[0].rstrip()
        if line.strip() == start:
            on = True
        if on and line.strip():
            out.append(line.strip())
        if len(out) == count:
            break
    return out


def card_vm(theme, source, final_raw, frame_png):
    x, y, iw, ih = IMG
    fs = 128  # 2x the VM's 64 pixels, so it stays crisp
    code_w = iw - fs - 20
    parts = [f'<rect x="{x}" y="{y}" width="{iw}" height="{ih}" fill="#05070a"/>',
             f'<defs><clipPath id="code"><rect x="{x}" y="{y}" width="{code_w}" height="{ih}"/></clipPath></defs>',
             '<g clip-path="url(#code)">']
    for i, line in enumerate(asm_lines(source) or ["cell:", "MOV [cursor], AX"]):
        yy = y + 22 + i * 17
        if len(line) > 16:
            line = line[:15] + "…"
        if line.endswith(":"):
            parts.append(f'<text class="m" x="{x + 12}" y="{yy}" font-size="10.5" fill="{ASM_COLOURS["label"]}">{esc(line)}</text>')
            continue
        op, _, args = line.partition(" ")
        args = re.sub(r"(0x[0-9a-fA-F]+|\b\d+\b)", lambda mm: f'</tspan><tspan fill="{ASM_COLOURS["num"]}">{mm.group(0)}</tspan><tspan fill="{ASM_COLOURS["plain"]}">', esc(args))
        parts.append(f'<text class="m" x="{x + 20}" y="{yy}" font-size="10.5"><tspan fill="{ASM_COLOURS["op"]}">{esc(op)}</tspan>'
                     f'<tspan fill="{ASM_COLOURS["plain"]}"> {args}</tspan></text>')
    parts.append("</g>")
    parts.append(f'<image x="{x + iw - fs - 12}" y="{y + (ih - fs) // 2}" width="{fs}" height="{fs}" '
                 f'xlink:href="{png_uri(frame_png(final_raw, 2))}"/>')
    return card(theme, "".join(parts), "inventixVM",
                "16-bit VM in C with an assembler, MMU, JIT and a framebuffer. This loop draws the field above.",
                ["C", "assembler", "JIT"])
