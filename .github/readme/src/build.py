#!/usr/bin/env python3
"""Build the animated README images: the hero, the Work tiles, the stack ticker and the status dot.

GitHub strips JavaScript and CSS from READMEs, but an SVG shown through <img> keeps its own
CSS animations. So each piece is a self-contained SVG with every image and font embedded as a
data URI (an SVG loaded as an image cannot fetch anything), in a light and a dark version.

    python3 .github/readme/src/build.py               # rebuild every SVG (needs Chrome + cwebp)
    python3 .github/readme/src/build.py --obra        # also re-render card-obra-half-*.webp
    python3 .github/readme/src/build.py --stillwater  # also re-render card-stillwater-*.webp
    python3 .github/readme/src/build.py --santacircle # also re-render card-santacircle-*.webp

Standard library only. Icons are from skillicons.dev (MIT); fonts are Bricolage Grotesque, plus
Inter and JetBrains Mono in the two card templates (all OFL).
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

def data_uri(path: Path, mime: str) -> str:
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"


def pct(x: float) -> str:
    return f"{x:.3f}".rstrip("0").rstrip(".") + "%"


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
    ("Firebase Cloud Messaging", None), ("Resend", None), ("Supabase", None),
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
     ["flutter", "nodejs", "mongodb"], ["Socket.io"], True),
    ("picklewhere", "picklewhere", "PickleWhere", "Find and book pickleball courts across Metro Cebu, with a portal for court operators.",
     ["nextjs", "ts", "mongodb", "tailwind"], [], True),
    ("cr8", "cr8", "CR8", "A Cebu artist marketplace with a storefront, cart, wishlist and admin dashboard.",
     ["react", "ts", "tailwind", "php"], [], True),
    ("santacircle", "santacircle", "SantaCircle", "Run a Secret Santa from the group chat: one link, one draw, and nobody peeks.",
     ["nextjs", "ts", "tailwind"], ["Supabase"], False),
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
    for theme in INK:
        render_webp("obra-card.html", {"theme": theme}, "900,680", OUT / f"card-obra-half-{theme}.webp")


def render_stillwater_card() -> None:
    for theme in INK:
        render_webp("stillwater-card.html", {"theme": theme}, "900,680", OUT / f"card-stillwater-{theme}.webp")


def render_santacircle_card() -> None:
    for theme in INK:
        render_webp("santacircle-card.html", {"theme": theme}, "900,680", OUT / f"card-santacircle-{theme}.webp")


def main() -> None:
    if "--obra" in sys.argv:
        render_obra_card()
    if "--stillwater" in sys.argv:
        render_stillwater_card()
    if "--santacircle" in sys.argv:
        render_santacircle_card()
    gatchalian_w, lead_w, *ticker_w = measure([
        (NAME[-1][-1], NAME_SIZE, NAME_WEIGHT, NAME_TRACK), (LEAD, LEAD_SIZE, 400, 0),
        *((label, TICKER_SIZE, TICKER_WEIGHT, 0) for label, _ in TICKER),
    ])
    for theme in INK:
        builds = (
            ("hero", lambda t: hero(t, gatchalian_w, lead_w)),
            ("ticker", lambda t: ticker(t, ticker_w)), ("dot", status_dot),
        )
        for name, build in builds:
            path = OUT / f"{name}-{theme}.svg"
            path.write_text(build(theme))
            print(f"{path.relative_to(OUT.parent.parent)}  {path.stat().st_size / 1024:.0f} KB")
    build_tiles()  # after the cards, since each tile crops one


if __name__ == "__main__":
    main()
