#!/usr/bin/env python3
"""Build the animated README images: the project carousel and the tech stack marquee.

GitHub strips JavaScript and CSS from READMEs, but an SVG shown through <img> keeps its own
CSS animations. So both "interactive" pieces are self-contained SVGs with every image and font
embedded as a data URI (an SVG loaded as an image cannot fetch anything).

    python3 .github/readme/src/build.py           # rebuild the four SVGs
    python3 .github/readme/src/build.py --obra    # also re-render card-obra-half-*.webp (needs Chrome + cwebp)
    python3 .github/readme/src/build.py --stillwater  # also re-render card-stillwater-*.webp (needs Chrome + cwebp)
    python3 .github/readme/src/build.py --thumbs  # also re-render thumb-*.webp (needs Chrome + cwebp)

Standard library only. Icons are from skillicons.dev (MIT), fonts are Inter, JetBrains Mono and Bricolage Grotesque (OFL).
"""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from html import escape
from pathlib import Path
from urllib.parse import urlencode

SRC = Path(__file__).resolve().parent
OUT = SRC.parent

EASE = "cubic-bezier(0.22, 1, 0.36, 1)"

THEMES = {
    "light": {
        "muted": "#59636e", "accent": "#1a8a57", "dot": "#d0d7de",
        "chip_bg": "#eef2f5", "chip_border": "#d8dee5", "chip_text": "#1f2328",
    },
    "dark": {
        "muted": "#9198a1", "accent": "#36d589", "dot": "#30363d",
        "chip_bg": "#262c35", "chip_border": "#2f3640", "chip_text": "#f1f7fc",
    },
}

# Order is the carousel order. Card art lives next to the README as card-<slug>-<theme>.webp.
PROJECTS = ["obra-half", "stillwater", "moodiary", "picklewhere", "cr8", "minima"]

# The linked strip under the carousel: (file name, card slug, title). GitHub shows the carousel
# as one <img>, so it cannot link a slide; each project needs its own image to click.
THUMBS = [
    ("obra", "obra-half", "O.B.R.A."), ("stillwater", "stillwater", "Stillwater"), ("moodiary", "moodiary", "Moodiary"),
    ("picklewhere", "picklewhere", "PickleWhere"), ("cr8", "cr8", "CR8"), ("minima", "minima", "Minima Timer"),
]

# Card slugs of projects built with a team (more than one contributor on GitHub). Their carousel
# cards and thumbnails get a "Team" chip on the cover.
TEAM = {"obra-half", "stillwater"}

# Marquee top row: (skillicons id, label).
ICONS = [
    ("ts", "TypeScript"), ("js", "JavaScript"), ("py", "Python"), ("dart", "Dart"), ("java", "Java"),
    ("cs", "C#"), ("php", "PHP"), ("c", "C"), ("react", "React"), ("nextjs", "Next.js"),
    ("tailwind", "Tailwind"), ("vite", "Vite"), ("html", "HTML"), ("css", "CSS"), ("flutter", "Flutter"),
    ("dotnet", ".NET MAUI"), ("godot", "Godot"), ("nodejs", "Node.js"), ("express", "Express"),
    ("fastapi", "FastAPI"), ("mongodb", "MongoDB"), ("firebase", "Firebase"), ("pytorch", "PyTorch"),
    ("vercel", "Vercel"), ("git", "Git"), ("github", "GitHub"), ("vscode", "VS Code"), ("postman", "Postman"),
]

# Marquee bottom row: tools skillicons has no icon for, shown as text chips.
CHIPS = [
    "Socket.io", "Mongoose", "ONNX", "ConceptNet", "Groq", "Llama", "Gemini", "GPT", "Claude",
    "DigitalOcean", "Render", "Railway", "Google Places", "OpenStreetMap", "Firebase Cloud Messaging", "Resend",
]


def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def pct(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") + "%"


def font_faces() -> str:
    inter = data_uri(SRC / "fonts/inter-latin.woff2", "font/woff2")
    mono = data_uri(SRC / "fonts/jbmono-latin.woff2", "font/woff2")
    return (
        f'@font-face{{font-family:"Inter";src:url({inter}) format("woff2");font-weight:100 900}}'
        f'@font-face{{font-family:"JetBrains Mono";src:url({mono}) format("woff2");font-weight:500}}'
    )


# --- Project carousel -------------------------------------------------------------------------
# A coverflow: the active card sits in the middle at full size, its neighbours peek in from the
# edges, smaller and faded. Every card runs the same keyframes, offset by its index.

def carousel(theme: str) -> str:
    c = THEMES[theme]
    n = len(PROJECTS)
    hold, move = 3.4, 0.8
    step = hold + move
    cycle = step * n
    w, h = 1000, 470
    cw, ch = 540, 408  # card art is 900x680
    cy = 4 + ch / 2
    # side_dx leaves about 50 units of air between the active card and its neighbours.
    side_scale, side_dx, far_dx, side_opacity = 0.86, 552, 1104, 0.62

    def pose(pos: int) -> str:
        dx = {0: 0, 1: side_dx, -1: -side_dx, 2: far_dx, -2: -far_dx}[pos]
        s = 1 if pos == 0 else side_scale
        o = {0: 1, 1: side_opacity, -1: side_opacity}.get(pos, 0)
        return f"transform:translate({dx}px,0px) scale({s});opacity:{o}"

    # Card path through one cycle, one slot per step, starting in the middle: 0 -> -1 -> -2 ->
    # (jump off-screen) +2 -> +1 -> 0. With more than five cards, the extra steps wait at +2,
    # which is off-screen and invisible. Needs at least five cards.
    def slot(k: int) -> int:
        return {0: 0, 1: -1, 2: -2, n - 1: 1}.get(k, 2)

    hold_end = hold / cycle * 100
    seg = step / cycle * 100
    frames = []
    for k in range(n):
        frames += [(k * seg, slot(k)), (k * seg + hold_end, slot(k))]
        if slot(k) == -2:  # invisible at both -2 and +2, so cross the stage in one frame
            frames.append((k * seg + hold_end + 0.01, 2))
    frames.append((100, 0))
    card_kf = "".join(f"{pct(p)}{{{pose(pos)}}}" for p, pos in frames)

    dot_gap = 28
    dot_x = [w / 2 + (i - (n - 1) / 2) * dot_gap for i in range(n)]
    dot_y = ch + 34
    pill_w = 26
    pill_frames = []
    for i in range(n):
        x = dot_x[i] - dot_x[0]
        pill_frames += [(i * seg, x), (i * seg + hold_end, x)]
    pill_frames.append((100, 0))
    pill_kf = "".join(f"{pct(p)}{{transform:translate({x}px,0px)}}" for p, x in pill_frames)
    fill_end = hold / step * 100

    css = (
        f".c{{animation:card {cycle}s {EASE} infinite}}"
        f"@keyframes card{{{card_kf}}}"
        f".pill{{animation:pill {cycle}s {EASE} infinite}}"
        f"@keyframes pill{{{pill_kf}}}"
        f".fill{{transform:scaleX(1);animation:fill {step}s linear infinite}}"
        f"@keyframes fill{{0%{{transform:scaleX(0)}}{pct(fill_end)}{{transform:scaleX(1)}}100%{{transform:scaleX(1)}}}}"
        "@media (prefers-reduced-motion:reduce){.c,.pill,.fill{animation:none}}"
    )
    if TEAM & set(PROJECTS):  # the Team chip is the carousel's only text
        inter = data_uri(SRC / "fonts/inter-latin.woff2", "font/woff2")
        css += f'@font-face{{font-family:"Inter";src:url({inter}) format("woff2");font-weight:100 900}}'
    # Team chip in card-art pixels (900x680), on the cover's top-right corner, styled like the
    # cards' own tech chips. Drawn here rather than baked into the art, so any card can have one.
    team_chip = (
        f'<g transform="translate({-cw / 2} {-ch / 2}) scale({cw / 900}) translate(727 31)">'
        f'<rect width="122" height="44" rx="22" fill="{c["chip_bg"]}" fill-opacity="0.94" '
        f'stroke="{c["chip_border"]}" stroke-width="2"/>'
        f'<g transform="translate(16 11)" fill="none" stroke="{c["chip_text"]}" stroke-width="2" '
        'stroke-linecap="round" stroke-linejoin="round"><circle cx="8" cy="7" r="3.5"/>'
        '<path d="M1.5 20v-1.5a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5V20"/>'
        '<path d="M15 3.6a3.5 3.5 0 0 1 0 6.8M17.5 13.6a5 5 0 0 1 3.5 4.9V20"/></g>'
        f'<text x="48" y="30" font-family="Inter" font-weight="600" font-size="22" '
        f'fill="{c["chip_text"]}">Team</text></g>'
    )
    cards = []
    for i, slug in enumerate(PROJECTS):
        href = data_uri(OUT / f"card-{slug}-{theme}.webp", "image/webp")
        delay = -((n - i) % n) * step
        cards.append(
            f'<g transform="translate({w / 2} {cy})">'
            f'<g class="c" style="animation-delay:{delay:g}s;{pose(slot((n - i) % n))}">'
            f'<image href="{href}" x="{-cw / 2}" y="{-ch / 2}" width="{cw}" height="{ch}"/>'
            f'{team_chip if slug in TEAM else ""}</g></g>'
        )
    dots = "".join(f'<circle cx="{x}" cy="{dot_y}" r="4.5" fill="{c["dot"]}"/>' for x in dot_x)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<title>Featured projects</title>
<defs>
<style>{css}</style>
<linearGradient id="edge" x1="0" x2="1" y1="0" y2="0">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.17" stop-color="#fff"/>
<stop offset="0.83" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
</linearGradient>
<mask id="fade"><rect width="{w}" height="{h}" fill="url(#edge)"/></mask>
<clipPath id="pillclip"><rect x="{-pill_w / 2}" y="-4.5" width="{pill_w}" height="9" rx="4.5"/></clipPath>
</defs>
<g mask="url(#fade)">{''.join(reversed(cards))}</g>
{dots}
<g transform="translate({dot_x[0]} {dot_y})"><g class="pill"><g clip-path="url(#pillclip)">
<rect x="{-pill_w / 2}" y="-4.5" width="{pill_w}" height="9" fill="{c["dot"]}"/>
<g transform="translate({-pill_w / 2} 0)"><rect class="fill" y="-4.5" width="{pill_w}" height="9" fill="{c["accent"]}"/></g>
</g></g></g>
</svg>
"""


# --- Tech stack marquee -----------------------------------------------------------------------
# Two rows that scroll forever in opposite directions. Each row is drawn once in <defs> and
# placed twice end to end, so sliding it by exactly one copy's width loops without a seam.

def stack(theme: str) -> str:
    c = THEMES[theme]
    w, h = 1000, 216
    speed = 48  # user units per second, the same for both rows so they feel like one belt
    # Gaps are kept wide on purpose so the belt reads as a calm row, not a packed strip.
    tile, tile_gap = 80, 56
    mono_size = 17
    mono_adv = 0.6 * mono_size  # JetBrains Mono advance is 600/1000 em
    chip_h, chip_pad, chip_gap = 40, 18, 24
    chips_y = 168
    sans = "Inter,-apple-system,'Segoe UI',sans-serif"
    mono = "'JetBrains Mono',ui-monospace,Menlo,monospace"

    icons = []
    for i, (icon, label) in enumerate(ICONS):
        href = data_uri(SRC / f"icons/{icon}-{theme}.svg", "image/svg+xml")
        icons.append(
            f'<g transform="translate({i * (tile + tile_gap)} 8)"><image href="{href}" width="{tile}" height="{tile}"/>'
            f'<text x="{tile / 2}" y="{tile + 28}" text-anchor="middle" font-family="{sans}" font-size="16" '
            f'font-weight="500" fill="{c["muted"]}">{escape(label)}</text></g>'
        )
    icons_w = len(ICONS) * (tile + tile_gap)

    chips, x = [], 0.0
    for chip in CHIPS:
        cw = len(chip) * mono_adv + 2 * chip_pad
        chips.append(
            f'<g transform="translate({x:.1f} 0)">'
            f'<rect x="0.75" y="0.75" width="{cw - 1.5:.1f}" height="{chip_h - 1.5}" rx="{chip_h / 2}" '
            f'fill="{c["chip_bg"]}" stroke="{c["chip_border"]}" stroke-width="1.5"/>'
            f'<text x="{chip_pad}" y="26" font-family="{mono}" font-weight="500" font-size="{mono_size}" '
            f'fill="{c["chip_text"]}">{escape(chip)}</text></g>'
        )
        x += cw + chip_gap
    chips_w = round(x, 1)

    css = (
        font_faces()
        + f".r1{{animation:left {icons_w / speed:.2f}s linear infinite}}"
        + f"@keyframes left{{from{{transform:translate(0px,0px)}}to{{transform:translate(-{icons_w}px,0px)}}}}"
        + f".r2{{animation:right {chips_w / speed:.2f}s linear infinite}}"
        + f"@keyframes right{{from{{transform:translate(-{chips_w}px,0px)}}to{{transform:translate(0px,0px)}}}}"
        + "@media (prefers-reduced-motion:reduce){.r1,.r2{animation:none}}"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<title>Tech stack</title>
<defs>
<style>{css}</style>
<g id="icons">{''.join(icons)}</g>
<g id="chips">{''.join(chips)}</g>
<linearGradient id="edge" x1="0" x2="1" y1="0" y2="0">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.12" stop-color="#fff"/>
<stop offset="0.88" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
</linearGradient>
<mask id="fade"><rect width="{w}" height="{h}" fill="url(#edge)"/></mask>
</defs>
<g mask="url(#fade)">
<g class="r1"><use href="#icons"/><use href="#icons" x="{icons_w}"/></g>
<g transform="translate(0 {chips_y})"><g class="r2"><use href="#chips"/><use href="#chips" x="{chips_w}"/></g></g>
</g>
</svg>
"""


# --- Hero ---------------------------------------------------------------------------------------
# Ink on GitHub's own page colour plus one mint accent. The SVG has no background, so it sits on
# GitHub's light or dark page without a box around it.

INK = {
    "light": {"ink": "#141716", "muted": "#6b716e", "mint": "#5fc192"},
    "dark": {"ink": "#ecefea", "muted": "#9aa19d", "mint": "#8fd3ae"},
}
DISPLAY = "'Bricolage Grotesque',sans-serif"

NAME = (("Kent", "Jester"), ("Gatchalian",))
NAME_SIZE, NAME_WEIGHT, NAME_TRACK = 176, 700, -0.035
LEAD = "I build "
PHRASES = ["games.", "web apps.", "mobile apps.", "apps with LLMs inside."]
LEAD_SIZE = 50


def bricolage_face() -> str:
    font = data_uri(SRC / "fonts/bricolage-latin.woff2", "font/woff2")
    return f'@font-face{{font-family:"Bricolage Grotesque";src:url({font}) format("woff2");font-weight:200 800}}'


def measure(runs: list[tuple[str, float, int, float]]) -> list[float]:
    """Advance widths of (text, size, weight, tracking in em) runs of Bricolage, from headless Chrome.

    SVG text cannot report its own width to the file that holds it, so anything placed right
    after a run (the mint full stop, the ticker's separators) needs the width up front.
    """
    spans = "".join(
        f'<span style="font-size:{size}px;font-weight:{weight};letter-spacing:{track}em">{escape(text)}</span>'
        for text, size, weight, track in runs
    )
    page = SRC / "_measure.html"
    page.write_text(
        "<!doctype html><meta charset='utf-8'><style>@font-face{font-family:'Bricolage Grotesque';"
        "src:url('fonts/bricolage-latin.woff2') format('woff2');font-weight:200 800}"
        "span{font-family:'Bricolage Grotesque';white-space:pre;position:absolute}</style>"
        f"<body>{spans}<pre id=out></pre><script>document.fonts.ready.then(()=>{{out.textContent="
        "'@@'+JSON.stringify([...document.querySelectorAll('span')].map(s=>s.getBoundingClientRect().width))+'@@'})"
        "</script>"
    )
    try:
        dom = subprocess.run(
            [CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files",
             "--virtual-time-budget=3000", "--dump-dom", page.as_uri()],
            check=True, capture_output=True, text=True,
        ).stdout
    finally:
        page.unlink()
    return json.loads(dom.split("@@")[1])


def hero(theme: str, gatchalian_w: float, lead_w: float) -> str:
    """The name outlines itself like a pen drawing, then fills with ink; a mint full stop lands
    last, and a line under it cycles through what gets built."""
    c = INK[theme]
    w, h = 1000, 452
    base1, base2, base3 = 146, 310, 420
    dash = 1100  # longer than any one glyph outline, so each letter draws in full

    words, k = [], 0
    for line, base in zip(NAME, (base1, base2)):
        spans = []
        for word in line:
            spans.append(f'<tspan class="nw" style="animation-delay:{k * 0.22:.2f}s">{escape(word)}</tspan>')
            k += 1
        words.append(f'<text x="0" y="{base}">{" ".join(spans)}</text>')

    r = 14
    dot = f'<circle class="stop" cx="{gatchalian_w + r + 2:.1f}" cy="{base2 - r}" r="{r}" fill="{c["mint"]}"/>'

    hold, move = 2.6, 0.5
    step = hold + move
    cycle = step * len(PHRASES)
    start = 3.1
    a, b, d = move / cycle * 100, step / cycle * 100, (step + move) / cycle * 100
    phrases = "".join(
        f'<text class="ph{" p0" if i == 0 else ""}" x="{lead_w:.1f}" y="{base3}" '
        f'style="animation-delay:{start + i * step:.2f}s">{escape(p)}</text>'
        for i, p in enumerate(PHRASES)
    )

    css = (
        bricolage_face()
        + f"text{{font-family:{DISPLAY}}}"
        + f".name{{font-size:{NAME_SIZE}px;font-weight:{NAME_WEIGHT};letter-spacing:{NAME_TRACK}em}}"
        + f".nw{{fill:{c['ink']};stroke:{c['ink']};stroke-width:1.6;stroke-linejoin:round;"
        f"stroke-opacity:0;stroke-dasharray:{dash};animation:draw 3s {EASE} both}}"
        # The stroke eases in and out, like a pen speeding up and settling; the fill uses EASE.
        + f"@keyframes draw{{0%{{stroke-dashoffset:{dash};stroke-opacity:1;fill-opacity:0;"
        "animation-timing-function:cubic-bezier(0.45,0,0.25,1)}"
        "55%{stroke-dashoffset:0;stroke-opacity:1;fill-opacity:0}"
        "85%{stroke-opacity:1;fill-opacity:1}100%{stroke-dashoffset:0;stroke-opacity:0;fill-opacity:1}}"
        + f".stop{{transform-box:fill-box;transform-origin:center;animation:pop .6s {EASE} 2.7s both}}"
        + "@keyframes pop{from{transform:scale(0)}to{transform:scale(1)}}"
        + f".lead{{font-size:{LEAD_SIZE}px;font-weight:400}}"
        + f".lead text{{fill:{c['muted']}}}.lead .ph{{fill:{c['ink']};opacity:0;animation:ph {cycle:g}s {EASE} infinite both}}"
        + ".lead .p0{opacity:1}"
        + f"@keyframes ph{{0%{{opacity:0;transform:translate(0px,20px)}}{pct(a)}{{opacity:1;transform:translate(0px,0px)}}"
        f"{pct(b)}{{opacity:1;transform:translate(0px,0px)}}{pct(d)}{{opacity:0;transform:translate(0px,-20px)}}"
        "100%{opacity:0;transform:translate(0px,-20px)}}"
        + "@media (prefers-reduced-motion:reduce){.nw,.stop,.lead .ph{animation:none}}"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<title>Kent Jester Gatchalian. I build games, web apps, mobile apps, and apps with LLMs inside.</title>
<style>{css}</style>
<g class="name">{''.join(words)}</g>
{dot}
<g class="lead"><text x="0" y="{base3}">{escape(LEAD.strip())}</text>{phrases}</g>
</svg>
"""


# --- Stack ticker -------------------------------------------------------------------------------
# One slow row of logos with their names beside them, in the display face. Tools with no logo get
# a mint dot in its place. Drawn once in <defs> and placed twice end to end, so sliding it by one
# copy's width loops without a seam.

# (label, skillicons id or None)
TICKER = [
    ("TypeScript", "ts"), ("JavaScript", "js"), ("Python", "py"), ("Dart", "dart"), ("Java", "java"),
    ("C#", "cs"), ("PHP", "php"), ("C", "c"), ("React", "react"), ("Next.js", "nextjs"),
    ("Tailwind", "tailwind"), ("Vite", "vite"), ("HTML", "html"), ("CSS", "css"), ("Flutter", "flutter"),
    (".NET MAUI", "dotnet"), ("Godot", "godot"), ("Node.js", "nodejs"), ("Express", "express"),
    ("FastAPI", "fastapi"), ("MongoDB", "mongodb"), ("Firebase", "firebase"), ("PyTorch", "pytorch"),
    ("Vercel", "vercel"), ("Git", "git"), ("GitHub", "github"), ("VS Code", "vscode"), ("Postman", "postman"),
    ("Socket.io", None), ("Mongoose", None), ("ONNX", None), ("ConceptNet", None), ("Groq", None),
    ("Llama", None), ("Gemini", None), ("GPT", None), ("Claude", None), ("DigitalOcean", None),
    ("Render", None), ("Railway", None), ("Google Places", None), ("OpenStreetMap", None),
    ("Firebase Cloud Messaging", None), ("Resend", None),
]
TICKER_SIZE, TICKER_WEIGHT = 34, 500


def ticker(theme: str, widths: list[float]) -> str:
    c = INK[theme]
    w, h = 1000, 84
    icon, icon_gap, gap, r = 56, 14, 56, 6
    mid = h / 2
    base = mid + 12  # optical middle of the label against the logo
    speed = 30  # user units per second: slow enough to read, quick enough to look alive

    parts, x = [], 0.0
    for (label, icon_id), lw in zip(TICKER, widths):
        if icon_id:
            href = data_uri(SRC / f"icons/{icon_id}-{theme}.svg", "image/svg+xml")
            parts.append(f'<image href="{href}" x="{x:.1f}" y="{mid - icon / 2}" width="{icon}" height="{icon}"/>')
            x += icon + icon_gap
        else:
            parts.append(f'<circle cx="{x + r:.1f}" cy="{mid}" r="{r}"/>')
            x += 2 * r + icon_gap
        parts.append(f'<text x="{x:.1f}" y="{base}">{escape(label)}</text>')
        x += lw + gap
    total = round(x, 1)

    css = (
        bricolage_face()
        + f"text{{font-family:{DISPLAY};font-size:{TICKER_SIZE}px;font-weight:{TICKER_WEIGHT};fill:{c['muted']}}}"
        + f"circle{{fill:{c['mint']}}}"
        + f".belt{{animation:slide {total / speed:.1f}s linear infinite}}"
        + f"@keyframes slide{{from{{transform:translate(0px,0px)}}to{{transform:translate(-{total}px,0px)}}}}"
        + "@media (prefers-reduced-motion:reduce){.belt{animation:none}}"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
<title>Stack: {escape(", ".join(label for label, _ in TICKER))}</title>
<defs>
<style>{css}</style>
<g id="row">{''.join(parts)}</g>
<linearGradient id="edge" x1="0" x2="1" y1="0" y2="0">
<stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset="0.08" stop-color="#fff"/>
<stop offset="0.92" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity="0"/>
</linearGradient>
<mask id="fade"><rect width="{w}" height="{h}" fill="url(#edge)"/></mask>
</defs>
<g mask="url(#fade)"><g class="belt"><use href="#row"/><use href="#row" x="{total}"/></g></g>
</svg>
"""


# --- Status dot ---------------------------------------------------------------------------------
# A small mint dot with a slow ring breathing out of it, set inline before the "Now" line.

def status_dot(theme: str) -> str:
    mint = INK[theme]["mint"]
    css = (
        f".ring{{transform-box:fill-box;transform-origin:center;animation:ring 2.4s {EASE} infinite}}"
        "@keyframes ring{0%{transform:scale(1);opacity:.55}70%,100%{transform:scale(2.6);opacity:0}}"
        "@media (prefers-reduced-motion:reduce){.ring{animation:none;opacity:0}}"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" width="24" height="24">
<title>Live</title>
<style>{css}</style>
<circle class="ring" cx="12" cy="12" r="4.5" fill="{mint}"/>
<circle cx="12" cy="12" r="4.5" fill="{mint}"/>
</svg>
"""


# --- Work tiles ---------------------------------------------------------------------------------
# One image per project, so each can be its own link. 420 wide: two fit GitHub's 846px README
# column side by side, and on a phone each takes a row at close to full size. The tile is laid out
# in tile.html (real text wrapping), rendered at 2x, then wrapped in an SVG that fades it up.

# (file name, card slug, name, description, skillicons ids, techs with no icon, team project)
WORK = [
    ("obra", "obra-half", "O.B.R.A.", "Draw a creature to become it, or an object to use it. Our thesis game.",
     ["godot", "py", "pytorch"], ["ONNX"], True),
    ("stillwater", "stillwater", "Stillwater", "Eight CPU scheduling algorithms swim as koi in an ASCII pond.",
     ["nextjs", "ts", "tailwind", "py"], [], True),
    ("moodiary", "moodiary", "Moodiary", "Mood tracking and journaling with AI insights, a mood calendar and forums.",
     ["flutter", "nodejs", "mongodb"], ["Socket.io"], False),
    ("picklewhere", "picklewhere", "PickleWhere", "Find and book pickleball courts across Metro Cebu, with a portal for court operators.",
     ["nextjs", "ts", "mongodb", "tailwind"], [], False),
    ("cr8", "cr8", "CR8", "A Cebu artist marketplace with a storefront, cart, wishlist and admin dashboard.",
     ["react", "ts", "tailwind", "php"], [], False),
    ("minima", "minima", "Minima Timer", "A minimal countdown timer with circular progress and a soft bell.",
     ["react", "vite"], ["Web Audio"], False),
]
TILE_W, TILE_H = 420, 326


def tile(theme: str, index: int, raster: Path, title: str) -> str:
    href = data_uri(raster, "image/webp")
    css = (
        f".t{{animation:rise .8s {EASE} {0.15 + index * 0.09:.2f}s both}}"
        "@keyframes rise{from{opacity:0;transform:translate(0px,20px)}to{opacity:1;transform:translate(0px,0px)}}"
        "@media (prefers-reduced-motion:reduce){.t{animation:none}}"
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {TILE_W} {TILE_H}" width="{TILE_W}" height="{TILE_H}">
<title>{escape(title)}</title>
<style>{css}</style>
<image class="t" href="{href}" width="{TILE_W}" height="{TILE_H}"/>
</svg>
"""


def build_tiles() -> None:
    for i, (name, card, title, desc, icons, extra, team) in enumerate(WORK):
        for theme in INK:
            raster = SRC / f"_tile-{name}-{theme}.webp"
            query = {"card": card, "name": title, "desc": desc, "icons": ",".join(icons),
                     "extra": ",".join(extra), "team": "1" if team else "", "theme": theme}
            render_webp("tile.html", query, f"{TILE_W},{TILE_H}", raster, scale=2)
            path = OUT / f"tile-{name}-{theme}.svg"
            path.write_text(tile(theme, i, raster, f"{title}. {desc}"))
            raster.unlink()
            print(f"{path.relative_to(OUT.parent.parent)}  {path.stat().st_size / 1024:.0f} KB")


CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def render_webp(page: str, query: dict[str, str], size: str, out: Path, scale: int = 1) -> None:
    """Screenshot src/<page>?<query> in headless Chrome at <size> and save it to <out> as WebP."""
    png = SRC / f"{out.stem}.png"
    subprocess.run([
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
        "--default-background-color=00000000", f"--force-device-scale-factor={scale}", f"--window-size={size}",
        "--virtual-time-budget=3000", f"--screenshot={png}", f"{(SRC / page).as_uri()}?{urlencode(query)}",
    ], check=True, capture_output=True)
    subprocess.run(["cwebp", "-quiet", "-q", "90", "-alpha_q", "100", str(png), "-o", str(out)], check=True)
    png.unlink()
    print(f"{out.relative_to(OUT.parent.parent)}  {out.stat().st_size / 1024:.0f} KB")


def render_obra_card() -> None:
    for theme in THEMES:
        render_webp("obra-card.html", {"theme": theme}, "900,680", OUT / f"card-obra-half-{theme}.webp")


def render_stillwater_card() -> None:
    for theme in THEMES:
        render_webp("stillwater-card.html", {"theme": theme}, "900,680", OUT / f"card-stillwater-{theme}.webp")


def render_thumbs() -> None:
    for name, card, title in THUMBS:
        for theme in THEMES:
            query = {"card": card, "name": title, "theme": theme, "team": "1" if card in TEAM else ""}
            render_webp("thumb.html", query, "480,300", OUT / f"thumb-{name}-{theme}.webp")


def main() -> None:
    if "--obra" in sys.argv:
        render_obra_card()
    if "--stillwater" in sys.argv:
        render_stillwater_card()
    if "--thumbs" in sys.argv:
        render_thumbs()  # after the cards, since each thumbnail crops one
    gatchalian_w, lead_w, *ticker_w = measure([
        (NAME[-1][-1], NAME_SIZE, NAME_WEIGHT, NAME_TRACK), (LEAD, LEAD_SIZE, 400, 0),
        *((label, TICKER_SIZE, TICKER_WEIGHT, 0) for label, _ in TICKER),
    ])
    for theme in THEMES:
        builds = (
            ("carousel", carousel), ("stack", stack),
            ("hero", lambda t: hero(t, gatchalian_w, lead_w)),
            ("ticker", lambda t: ticker(t, ticker_w)), ("dot", status_dot),
        )
        for name, build in builds:
            path = OUT / f"{name}-{theme}.svg"
            path.write_text(build(theme))
            print(f"{path.relative_to(OUT.parent.parent)}  {path.stat().st_size / 1024:.0f} KB")
    build_tiles()


if __name__ == "__main__":
    main()
